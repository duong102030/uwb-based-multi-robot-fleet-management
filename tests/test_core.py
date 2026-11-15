"""Atomic routing, reservation, transport and localization contract regressions."""

from pathlib import Path
import json
import math

import pytest

from communication.transport import Transport
from fleet.fleet_manager import FleetManager
from fleet.reservation_table import ReservationTable
from fleet.traffic_manager import TrafficManager
from localization.ground_truth import Pose
from localization.uwb_simulator import UWBSimulator
from planning.astar import astar
from planning.conflict_detector import wait_cycles
from planning.graph import Graph
from robot.mecanum_controller import MecanumController
from robot.robot_agent import RobotAgent
from robot.safety_controller import SafetyController
from robot.safety_controller import circle_rect_clearance

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def world():
    """Load a fresh warehouse configuration for each test without simulator state."""

    return json.loads((ROOT / 'config/warehouse.json').read_text())


@pytest.mark.unit
def test_shortest_path_and_unreachable(world):
    """A* must resolve station aliases and fail when blocked nodes disconnect the route."""

    g = Graph(world)
    assert astar(g, 'Pickup_A', 'Drop_A') == ['MW', 'MC', 'ME']

    with pytest.raises(ValueError):
        astar(g, 'MW', 'ME', {'MC', 'NW', 'SW'})


@pytest.mark.unit
def test_atomic_headon_and_stale_release():
    """An opposing edge request or stale/uncleared release must not steal ownership."""

    t = ReservationTable()
    a = t.acquire('A', {'node:X', 'edge:A:B'})
    assert t.acquire('B', {'edge:A:B', 'node:Y'}) is None
    assert 'node:Y' not in t.resources
    assert not t.release('A', 'old', True)
    assert not t.release('A', a, False)
    assert t.release('A', a, True)
    b = t.acquire('B', {'edge:A:B'})
    assert not t.release('A', a, True)
    assert t.valid('B', b)


@pytest.mark.unit
def test_timeout_keeps_lock():
    """Heartbeat timeout must retain BLOCKED resources and prevent another grant."""

    m = TrafficManager(lambda *args, **kw: None, timeout=0.5)
    m.request('A', 'reqA', {'X'}, 0)
    m.update(0)
    token = m.active['A'][1]
    m.table.enter('A', token, 'X')
    m.request('B', 'reqB', {'X'}, 0.1)
    m.update(0.7)
    assert m.table.resources['X'].state == 'BLOCKED'
    assert 'B' not in m.active
    assert not m.release('A', token, True)


@pytest.mark.unit
def test_fifo_no_starvation():
    """Repeated intersecting requests must receive ownership in original FIFO order."""

    m = TrafficManager(lambda *args, **kw: None)

    for i in range(20):
        m.request(str(i), f'req{i}', {'X'}, i * 0.01)

    order = []

    for i in range(20):
        m.update(i * 0.02)
        owner = next(iter(m.active))
        order.append(owner)
        assert m.release(owner, m.active[owner][1], True)

    assert order == [str(i) for i in range(20)]


@pytest.mark.unit
def test_deadlock_detection_and_atomic_prevention():
    """Cycle diagnostics must detect a synthetic cycle while bundles prevent hold-and-wait."""

    assert wait_cycles({'A': {'B'}, 'B': {'C'}, 'C': {'A'}}) == [('A', 'B', 'C')]
    m = TrafficManager(lambda *args, **kw: None)
    m.request('A', 'rA', {'X', 'Y'}, 0)
    m.request('B', 'rB', {'Y', 'X'}, 0)
    m.update(0)
    assert len(m.active) == 1
    assert not wait_cycles({'B': {'A'}})


@pytest.mark.parametrize(
    'velocity',
    [
        (0.5, 0, 0),
        (-0.5, 0, 0),
        (0, 0.5, 0),
        (0, -0.5, 0),
        (0, 0, 0.5),
        (0, 0, -0.5),
        (0.4, 0.3, 0.2),
    ],
)
@pytest.mark.unit
def test_mecanum_roundtrip(velocity):
    """Forward/inverse wheel transforms must preserve all tested body velocity directions."""

    m = MecanumController(0.075, 0.23, 0.22)
    assert m.body(m.wheels(*velocity)) == pytest.approx(velocity)


@pytest.mark.unit
def test_multilateration_exact_and_dropout(world):
    """Noiseless ranges must recover XY; complete dropout must keep localization invalid."""

    u = UWBSimulator({'mode': 'L2', 'sigma_m': 0}, world['anchors'], 0.36, 2)

    for x, y in [(-7, 0), (0, 4.5), (7, -4.5), (1, 2)]:
        ranges = [
            math.sqrt((x - a[0]) ** 2 + (y - a[1]) ** 2 + (0.36 - a[2]) ** 2)
            for a in world['anchors']
        ]
        ex, ey, _ = u.multilaterate(ranges)
        assert (ex, ey) == pytest.approx((x, y), abs=1e-08)

    u = UWBSimulator({'mode': 'L1', 'dropout': 1}, world['anchors'], 0.36, 1)
    assert not u.update((9, 9, 0), 0).valid


@pytest.mark.unit
def test_transport_delay_loss_duplicates():
    """Delayed duplicate packets must retain sequence; complete loss delivers nothing."""

    t = Transport({'delay_s': 0.2, 'duplicate': 1}, 1)
    t.send('RELEASE', 'A', 0, token='old')
    assert t.receive(0.1) == []
    first = t.receive(0.2)
    second = t.receive(0.4)
    assert first[0].sequence == second[0].sequence
    t = Transport({'loss': 1}, 1)
    t.send('HEARTBEAT', 'A', 0)
    assert not t.receive(1)


@pytest.mark.unit
def test_parking_outside_conflict_zones_and_paths_clear(world):
    """Configured homes/routes must remain outside inflated zones, walls and racks."""

    for n in world['nodes'].values():
        if n['type'] == 'parking':
            for z in world['zones'].values():
                assert (
                    abs(n['x'] - z['x']) > z['half_size'] + 0.4
                    or abs(n['y'] - z['y']) > z['half_size'] + 0.4
                )

    for edge in world['edges']:
        a, b = [world['nodes'][edge[k]] for k in ('from', 'to')]

        for i in range(101):
            t = i / 100
            x = a['x'] + (b['x'] - a['x']) * t
            y = a['y'] + (b['y'] - a['y']) * t
            assert 9 - abs(x) - 0.4 >= 0 and 6 - abs(y) - 0.4 >= 0
            assert all((circle_rect_clearance(x, y, 0.4, r) > 0 for r in world['racks']))


@pytest.mark.unit
def test_safety_stale_and_braking(world):
    """Atomic safety must distinguish stale pose, insufficient gap and invalid grant."""

    c = json.loads((ROOT / 'config/robots.json').read_text())
    s = SafetyController(c)
    p = Pose(0, 0, 0, 0, 0, 'L0')
    assert s.check(p, 1, (0.65, 0, 0), 99, True) == 'LOCALIZATION_STALE'
    assert s.check(p, 0, (0.65, 0, 0), 0.2, True) == 'OBSTACLE'
    assert s.check(p, 0, (0.65, 0, 0), 99, False) == 'NO_VALID_GRANT'
    assert s.check(p, 0, (0.65, 0, 0), 99, True) is None


@pytest.mark.unit
def test_announced_exit_blocked_does_not_grant():
    """An announced closed exit must prevent acquisition until it is reopened."""

    m = TrafficManager(lambda *args, **kw: None)
    m.disabled = {'exit'}
    m.request('A', 'rA', {'zone', 'exit'}, 0)
    m.update(0)
    assert not m.active and (not m.table.resources)
    m.disabled.clear()
    m.update(1)
    assert 'A' in m.active


@pytest.mark.unit
def test_delayed_grant_cannot_start_another_task(world):
    """A previous task grant must not start the current ungranted task."""

    c = json.loads((ROOT / 'config/robots.json').read_text())
    a = RobotAgent('AMR_01', 'Home_01', Graph(world), c)
    a.assign({'id': 'new', 'stops': ['Drop_A']}, 0)
    a.grant('AMR_01:old', 'old-token')
    assert a.token is None and a.status.state == 'REQUESTING'


@pytest.mark.integration
def test_late_wait_cannot_reactivate_completed_agent(world):

    """A late WAIT for completed work must not change an idle agent back to waiting."""

    class Logger:
        """Collect no events; satisfy the fleet event-sink interface for this regression."""

        def event(self, *args, **kwargs):
            """Accept simulation-time event arguments without invoking external services."""

            pass
    c = json.loads((ROOT / 'config/robots.json').read_text())
    scenario = json.loads((ROOT / 'config/scenarios/demo.json').read_text())
    f = FleetManager(Graph(world), world, c, scenario, Logger())
    a = f.agents['AMR_01']
    a.request_id = 'finished'
    a.status.state = 'IDLE'
    a.task = None
    f.bus.send('RESERVE_WAIT', a.id, 0, request_id='finished', reason='RESOURCE_BUSY')
    f.handle_messages()
    assert a.status.state == 'IDLE'
