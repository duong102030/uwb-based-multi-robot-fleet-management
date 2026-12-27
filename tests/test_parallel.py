"""Timed fleet, load/braking, phase pause and HTTP command boundary regressions."""

from pathlib import Path
import json
import math
import urllib.error
import urllib.request

import numpy as np
import pytest

from adapters.mock_adapter import MockAdapter
from fleet.parallel_fleet import ParallelFleet
from localization.ground_truth import Pose
from planning.graph import Graph
from planning.timed_trajectory import Segment, swept_minimum
from robot.adaptive_cruise import AdaptiveCruise
from robot.motion_profile import limits, stopping_distance, safe_speed
from tools.dashboard import Dashboard

ROOT = Path(__file__).resolve().parents[1]


class Log:
    """Capture ordered event arguments for deterministic controller assertions."""

    def __init__(self):
        """Initialize an independent event list for each test fleet."""

        self.events = []

    def event(self, *args, **kwargs):
        """Accept simulation-time event arguments without invoking external services."""

        self.events.append((args, kwargs))


def make_fleet(mode='L0', seed=42):
    """Create isolated timed controller/mock adapter state.

    Args:
        mode: L0 or the demo noisy localization mode.
        seed: Reproducible sensor/transport seed.

    Returns:
        (ParallelFleet, MockAdapter) using effective scenario overrides.
    """

    w = json.loads((ROOT / 'config/warehouse.json').read_text())
    c = json.loads((ROOT / 'config/robots.json').read_text())
    s = json.loads((ROOT / 'config/scenarios/demo.json').read_text())
    s['seed'] = seed
    c.update(s['robot_overrides'])

    if mode == 'L0':
        s['localization'] = {'mode': 'L0'}

    f = ParallelFleet(Graph(w), w, c, s, Log())

    return (f, MockAdapter(w, c, s['robots']))


@pytest.mark.unit
def test_payload_limits_and_stopping_inverse():
    """Load must constrain motion and the inverse stopping envelope must round-trip."""

    f, _ = make_fleet()
    c = f.c
    empty = limits(c, 0)
    loaded = limits(c, 1500)
    assert loaded['acceleration'] < empty['acceleration']
    assert loaded['brake'] <= empty['brake']

    for v in [0.0, 0.5, 1.5, 2.0]:
        d = stopping_distance(v, loaded['brake'], 0.25, 0.2)
        assert safe_speed(d, loaded['brake'], 0.25, 0.2) == pytest.approx(v)

    for payload in [-1, float('nan'), float('inf'), 1501]:
        with pytest.raises(ValueError):
            limits(c, payload)


@pytest.mark.unit
def test_swept_check_catches_between_sample_head_on():
    """Continuous interval checking must catch a crossing absent at sample endpoints."""

    a = np.array([[-1.0, 0], [1.0, 0]])
    b = np.array([[1.0, 0], [-1.0, 0]])
    assert swept_minimum(a, b) == pytest.approx(0)
    assert swept_minimum(a, np.array([[-1.0, 2], [1.0, 2]])) == pytest.approx(2)


@pytest.mark.unit
def test_quintic_endpoints_and_monotonicity():
    """Quintic progress must reach endpoints without reversing along the segment."""

    s = Segment(2, 6, (0, 0), (4, 0), 'A', 'B')
    assert s.point(2) == (0, 0) and s.point(6) == (4, 0)
    points = [s.point(t)[0] for t in np.linspace(2, 6, 100)]
    assert points == sorted(points)


@pytest.mark.unit
def test_acc_responds_to_gap_age_and_payload():
    """ACC must reduce the speed bound for closer or older in-corridor peers."""

    f, _ = make_fleet()
    acc = AdaptiveCruise(f.c)
    p = {'A': Pose(0, 0, 0, 0, 0, 'L0'), 'B': Pose(3, 0, 0, 0, 0, 'L0')}
    velocity = {'A': (1.0, 0.0), 'B': (0.0, 0.0)}
    m = limits(f.c, 1500)
    close = acc.evaluate('A', (1, 0), p, velocity, m, 0, 8)
    p['B'].x = 6
    far = acc.evaluate('A', (1, 0), p, velocity, m, 0, 8)
    stale = acc.evaluate('A', (1, 0), p, velocity, m, 1, 8)
    assert close['leader'] == 'B' and close['speed_limit_mps'] < far['speed_limit_mps']
    assert stale['speed_limit_mps'] < far['speed_limit_mps']
    p['B'].y = 3
    assert acc.evaluate('A', (1, 0), p, velocity, m, 0, 8)['leader'] is None


@pytest.mark.parametrize('mode,seed', [('L0', 42), ('L2', 42), ('L2', 43), ('L2', 44)])
@pytest.mark.integration
def test_parallel_missions_are_concurrent_and_clear(mode, seed):
    """Seeded L0/L2 missions must complete concurrently within the tracking envelope."""

    f, a = make_fleet(mode, seed)
    simultaneous = 0
    minimum = 99.0
    max_error = 0

    for _ in range(4000):
        now, truth = a.read()
        cmd, status, zones, est = f.tick(a, truth, now)
        assert not f.fault_reason, (f.fault_reason, now)
        simultaneous = max(simultaneous, sum((math.hypot(*c[:2]) > 0.05 for c in cmd.values())))
        points = list(truth.values())
        minimum = min(
            minimum,
            min((math.dist(x[:2], y[:2]) for i, x in enumerate(points) for y in points[i + 1:])),
        )

        for r, p in truth.items():
            assert f.reservation_valid(r, p), (r, now)

            if r in f.reservations.plans:
                max_error = max(max_error, math.dist(p[:2], f.reservations.plans[r].at(f.phase)))

        if f.done:
            break

        a.step(cmd, status, zones, est)

    assert len(f.completed) == 3
    assert simultaneous == 3
    assert minimum > 2 * f.c['radius_m']
    assert max_error <= f.c['tracking_envelope_m']


@pytest.mark.integration
def test_pause_resume_and_emergency_brake_are_not_instant():
    """Phase pause must hold/resume while fault braking respects the deceleration bound."""

    f, a = make_fleet()

    for _ in range(600):
        now, truth = a.read()
        out = f.tick(a, truth, now)
        a.step(*out)

        if max((math.hypot(*v) for v in f.velocities.values())) > 0.3:
            break

    assert max((math.hypot(*v) for v in f.velocities.values())) > 0.3
    f.set_paused(True)

    for _ in range(200):
        now, truth = a.read()
        out = f.tick(a, truth, now)
        a.step(*out)
        assert not f.fault_reason

    phase = f.phase

    for _ in range(10):
        now, truth = a.read()
        out = f.tick(a, truth, now)
        a.step(*out)

    assert f.phase == pytest.approx(phase)
    f.set_paused(False)

    for _ in range(150):
        now, truth = a.read()
        out = f.tick(a, truth, now)
        a.step(*out)

    assert f.phase > phase
    previous = dict(f.velocities)
    f._fault('TEST_FAULT')
    now, truth = a.read()
    f.tick(a, truth, now)

    for r, v in previous.items():
        before = math.hypot(*v)
        after = math.hypot(*f.velocities[r])
        assert before - after <= f.motion[r]['emergency_brake'] * f.c['dt_s'] + 1e-09

        if before > f.motion[r]['emergency_brake'] * f.c['dt_s']:
            assert after > 0


@pytest.mark.integration
def test_live_task_validation_and_queue():
    """Live task validation must reject duplicates and unsupported identifiers/payloads."""

    f, _ = make_fleet()
    task = {'id': 'live', 'robot': 'AMR_01', 'stops': ['Pickup_B'], 'payload_kg': 1000}
    assert f.submit(task) == task
    assert f.scheduler.queue[-1] == task

    for bad in [
        task,
        {**task, 'id': 'bad', 'payload_kg': float('nan')},
        {**task, 'id': 'bad', 'robot': 'X'},
        {**task, 'id': 'bad', 'stops': ['missing']},
    ]:
        with pytest.raises(ValueError):
            f.submit(bad)


@pytest.mark.integration
def test_missing_telemetry_faults_and_latches():
    """Telemetry loss must latch a fleet fault that operating Resume cannot clear."""

    f, a = make_fleet()
    f.bus.loss = 1

    for _ in range(30):
        now, truth = a.read()
        out = f.tick(a, truth, now)
        a.step(*out)

    assert f.fault_reason == 'HEARTBEAT_TIMEOUT'
    assert all((agent.status.state == 'FAULT' for agent in f.agents.values()))
    f.set_paused(False)
    assert f.fault_reason == 'HEARTBEAT_TIMEOUT'


@pytest.mark.integration
def test_dashboard_queue_applied_only_on_simulation_thread():
    """A 202 receipt must precede mutation; drain applies and cross-origin POST is rejected."""

    f, a = make_fleet()
    now, truth = a.read()
    f.tick(a, truth, now)
    d = Dashboard(0)

    try:
        d.update(now, truth, f, {}, f.world)
        url = f'http://127.0.0.1:{d.server.server_port}'
        task = {'id': 'http', 'robot': 'AMR_01', 'stops': ['Drop_A'], 'payload_kg': 1000}
        request = urllib.request.Request(
            url + '/api/tasks',
            json.dumps(task).encode(),
            {'Content-Type': 'application/json'},
        )

        with urllib.request.urlopen(request) as response:
            assert response.status == 202
            cid = json.load(response)['command_id']

        assert 'http' not in f.task_ids
        d.drain(f)
        assert 'http' in f.task_ids

        with urllib.request.urlopen(url + '/api/state') as response:
            assert json.load(response)['commands'][cid]['status'] == 'APPLIED'

        evil = urllib.request.Request(
            url + '/api/pause',
            b'{"paused":true}',
            {'Content-Type': 'application/json', 'Origin': 'http://evil.example'},
        )

        with pytest.raises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(evil)

        assert error.value.code == 403
    finally:
        d.close()


@pytest.mark.integration
def test_dashboard_jobs_can_be_added_after_initial_jobs_finish():
    """Finishing initial work must not prevent a later round-trip task from completing."""

    f, a = make_fleet()
    f.s['tasks'] = []
    f.scheduler.queue.clear()
    f.task_ids.clear()

    for i, (robot, station) in enumerate([('AMR_01', 'Pickup_A'), ('AMR_02', 'Pickup_B'), ('AMR_03', 'Station_C')]):
        f.submit({'id': f'live-{i}', 'robot': robot, 'stops': [station], 'payload_kg': 1000})

    for _ in range(4000):
        now, truth = a.read()
        out = f.tick(a, truth, now)
        assert not f.fault_reason

        if f.done:
            break

        a.step(*out)

    assert len(f.completed) == 3
    f.submit({'id': 'second-trip', 'robot': 'AMR_01', 'stops': ['Pickup_A'], 'payload_kg': 0})

    for _ in range(2000):
        now, truth = a.read()
        out = f.tick(a, truth, now)
        assert not f.fault_reason

        if f.done:
            break

        a.step(*out)

    assert len(f.completed) == 4


@pytest.mark.integration
def test_localization_loss_and_excess_uncertainty_latch_fault():
    """Dropout and excessive uncertainty must trigger the configured fault policy."""

    for change in ['dropout', 'noise']:
        f, a = make_fleet('L2')

        for localizer in f.localization.values():
            if change == 'dropout':
                localizer.c = {**localizer.c, 'dropout': 1.0}
            else:
                localizer.c = {**localizer.c, 'sigma_m': 0.6, 'max_uncertainty_m': 10.0}

        for _ in range(30):
            now, truth = a.read()
            out = f.tick(a, truth, now)
            a.step(*out)

        assert f.fault_reason in ('LOCALIZATION_STALE', 'LOCALIZATION_UNCERTAIN')


@pytest.mark.integration
def test_following_stationary_leader_at_two_mps_keeps_braking_margin():
    """Discrete braking commands must preserve the fixed clearance margin to a stopped leader."""

    f, _ = make_fleet()
    m = limits(f.c, 1500)
    gap = 10.0
    v = 2.0
    dt = 0.05
    margin = 0.2

    for _ in range(2000):
        requested = safe_speed(gap, m['brake'], 0.25, margin)
        v = max(0.0, v + max(-m['brake'] * dt, min(m['acceleration'] * dt, requested - v)))
        gap -= v * dt
        assert gap >= margin - 1e-08

        if v < 1e-06:
            break

    assert v < 1e-06
