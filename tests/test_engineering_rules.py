"""Regression coverage for validation, ownership, bounded work and audit evidence."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import copy
import json
import math
import os
import subprocess
import sys

import pytest

from adapters.geometry import clearance
from adapters.mock_adapter import MockAdapter
from config.validation import load_json, validate_configuration
from fleet.fleet_manager import FleetManager
from fleet.parallel_fleet import ParallelFleet
from localization.ground_truth import Pose
from localization.uwb_simulator import UWBSimulator
from planning.graph import Graph
from planning.timed_trajectory import Trajectory
from robot.motion_profile import limits
from tools import update_scene
from tools.evidence import (
    load_records,
    require_backend,
    require_cases,
    require_scene_checks,
    validate_junit,
    write_json_new,
)
from tools.run_logger import RunLogger
from tools.with_sim import SIMULATOR_EXECUTABLE, stop_owned_simulator, validate_launch
import main

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def setup_data():
    """Load fresh copies so validation probes cannot mutate another test's settings."""

    world = load_json(ROOT / 'config/warehouse.json')
    config = load_json(ROOT / 'config/robots.json')
    scenario = load_json(ROOT / 'config/scenarios/demo.json')
    config.update(scenario['robot_overrides'])
    return world, config, scenario


@pytest.mark.integration
def test_blocked_second_trip_keeps_waiting_at_home(setup_data):
    """A completed trajectory cannot grant or complete a later blocked task."""
    world, config, scenario = setup_data
    scenario.update(robots=2, localization={"mode": "L0"}, tasks=[
        {"id": "A", "robot": None, "stops": ["Pickup_A"]},
        {"id": "B", "robot": "AMR_01", "stops": ["Home_02"]},
    ])
    validate_configuration(world, config, scenario)
    fleet = ParallelFleet(Graph(world), world, config, scenario, Mock())
    adapter = MockAdapter(world, config, 2)
    while adapter.now < 25:
        now, truth = adapter.read()
        adapter.step(*fleet.tick(adapter, truth, now))
    assert [task["task_id"] for task in fleet.completed] == ["A"]
    assert fleet.agents["AMR_01"].status.safety_stop == "PLANNING_WAIT"
    assert "AMR_01" not in fleet.reservations.plans


@pytest.mark.integration
def test_idle_localization_fault_rejects_nominal_run(setup_data, tmp_path):
    """A timed fleet fault during an empty interactive session rejects the run."""
    _, _, scenario = setup_data
    scenario.update(tasks=[], interactive=True, duration_s=2, localization={"mode": "L1", "dropout": 1})
    scenario_path = tmp_path / "idle.json"
    scenario_path.write_text(json.dumps(scenario), encoding="utf-8")
    output = tmp_path / "run"
    args = main.parser().parse_args([
        "--backend", "mock", "--scenario", str(scenario_path), "--output", str(output),
    ])
    assert main.run(args) == 2
    metrics = load_json(output / "metrics.json")
    assert metrics["faults"] and not metrics["accepted"]


@pytest.mark.unit
def test_relocated_legacy_mock_manifest_rejected_as_native(tmp_path):
    """Legacy reports require a matching manifest before counting native runs."""
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    manifest = {"software": {"backend": "mock"}, "scenario": {"name": "demo", "seed": 42}}
    (run_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    records = [{"results": "/previous/checkout/run", "scenario": "demo", "seed": 42}]
    require_backend(records, "mock", tmp_path)
    with pytest.raises(ValueError, match="does not match"):
        require_backend(records, "coppelia", tmp_path)


@pytest.mark.parametrize(
    'scenario_path',
    sorted((ROOT / 'config/scenarios').glob('*.json')),
    ids=lambda path: path.stem,
)
@pytest.mark.unit
def test_shipped_scenarios_validate_before_side_effects(scenario_path):
    """Every shipped scenario must satisfy preflight after its effective overrides."""

    world = load_json(ROOT / 'config/warehouse.json')
    config = load_json(ROOT / 'config/robots.json')
    scenario = load_json(scenario_path)
    config.update(scenario.get('robot_overrides', {}))
    validate_configuration(world, config, scenario)


@pytest.mark.parametrize(
    'key,value',
    [('dt_s', 0), ('dt_s', math.nan), ('max_speed_mps', math.inf), ('heartbeat_timeout_s', True)],
)
@pytest.mark.unit
def test_invalid_effective_numeric_config(setup_data, key, value):
    """Invalid effective numeric settings must fail validation before execution."""

    world, config, scenario = setup_data
    config[key] = value

    with pytest.raises(ValueError):
        validate_configuration(world, config, scenario)


@pytest.mark.parametrize(
    'key,value',
    [('empty_mass_kg', 0), ('brake_force_n', -1), ('friction_coefficient', math.nan)],
)
@pytest.mark.unit
def test_invalid_force_profile_is_rejected(setup_data, key, value):
    """Invalid mass/force/divisor values must not produce a motion profile."""

    _, config, _ = setup_data
    config['motion'][key] = value

    with pytest.raises(ValueError):
        limits(config, 1000)


@pytest.mark.unit
def test_partial_motion_override_is_rejected_not_defaulted(setup_data):
    """A shallow motion replacement must be complete rather than receiving hidden defaults."""

    world, config, scenario = setup_data
    config.update({'motion': {'loaded_max_speed_mps': 1.5}})

    with pytest.raises(ValueError, match='complete'):
        validate_configuration(world, config, scenario)


@pytest.mark.parametrize('literal', ['NaN', 'Infinity', '-Infinity', '1e999'])
@pytest.mark.unit
def test_strict_json_rejects_nonfinite_literals(tmp_path, literal):
    """Named nonfinite values and overflowing exponents must fail strict JSON loading."""

    path = tmp_path / 'bad.json'
    path.write_text('{"value":' + literal + '}')

    with pytest.raises(ValueError):
        load_json(path)


@pytest.mark.parametrize(
    'change',
    [{'mode': 'INVALID'}, {'mode': 'L2', 'sigma_m': math.nan}, {'mode': 'L1', 'dropout': 1.1}],
)
@pytest.mark.unit
def test_localization_configuration_rejects_invalid_values(setup_data, change):
    """Estimator timing/noise/probability bounds must be enforced at construction."""

    world, _, _ = setup_data

    with pytest.raises(ValueError):
        UWBSimulator(change, world['anchors'], .36, 42)


@pytest.mark.parametrize('mode', ['atomic', 'timed'])
@pytest.mark.parametrize('invalid_field', ['x', 'yaw', 'measured_s', 'uncertainty_m'])
@pytest.mark.integration
def test_nonfinite_estimate_faults_without_truth_repair(setup_data, mode, invalid_field):
    """Corrupted estimates must fault with finite commands and no evaluator-truth correction."""

    world, config, scenario = setup_data
    scenario['localization'] = {'mode': 'L0'}
    log = SimpleNamespace(event=lambda *args, **kwargs: None)
    fleet_class = ParallelFleet if mode == 'timed' else FleetManager
    fleet = fleet_class(Graph(world), world, config, scenario, log)
    adapter = MockAdapter(world, config, 3)

    for _ in range(600):
        now, truth = adapter.read()
        output = fleet.tick(adapter, truth, now)
        adapter.step(*output)

        if math.hypot(*output[0]['AMR_01'][:2]) > .1:
            break

    previous = copy.copy(fleet.poses['AMR_01'])

    def corrupted_measurement(_truth, now):
        """Inject one nonfinite estimator field while retaining the normal sensor path."""

        pose = Pose(999., 999., 0., now, now, 'L2', .02, True)
        setattr(pose, invalid_field, math.nan)
        return pose
    fleet.localization['AMR_01'] = SimpleNamespace(update=corrupted_measurement)
    now, truth = adapter.read()
    commands, *_ = fleet.tick(adapter, truth, now)
    assert fleet.agents['AMR_01'].status.state == 'FAULT'
    assert not fleet.poses['AMR_01'].valid
    assert fleet.poses['AMR_01'].x == previous.x
    assert all(math.isfinite(value) for command in commands.values() for value in command)


@pytest.mark.integration
def test_duplicate_task_rejected_before_adapter_creation(setup_data, monkeypatch, tmp_path):
    """Duplicate task IDs must fail before acquiring simulator resources."""

    _, _, scenario = setup_data
    scenario['tasks'][1]['id'] = scenario['tasks'][0]['id']
    path = tmp_path / 'duplicate.json'
    path.write_text(json.dumps(scenario))
    create = Mock()
    monkeypatch.setattr(main, 'create_adapter', create)
    args = main.parser().parse_args(['--backend', 'mock', '--scenario', str(path)])

    with pytest.raises(ValueError, match='duplicate'):
        main.run(args)

    create.assert_not_called()


@pytest.mark.integration
def test_startup_error_closes_adapter_and_preserves_primary(monkeypatch, tmp_path):
    """Startup failure must close the acquired adapter without hiding the original error."""

    adapter = Mock()
    adapter.manifest.side_effect = ValueError('primary error')
    adapter.stop.side_effect = RuntimeError('cleanup error')
    monkeypatch.setattr(main, 'create_adapter', lambda *args: adapter)
    args = main.parser().parse_args(['--backend', 'mock', '--output', str(tmp_path / 'out')])

    with pytest.raises(ValueError, match='primary error') as caught:
        main.run(args)

    adapter.stop.assert_called_once()
    assert any('cleanup error' in note for note in caught.value.__notes__)


@pytest.mark.unit
def test_logger_constructor_closes_streams_on_manifest_failure(setup_data, monkeypatch, tmp_path):
    """Manifest failure must release streams opened earlier in logger construction."""

    world, config, scenario = setup_data
    opened = []
    original_open = Path.open

    def track_open(path, *args, **kwargs):
        """Record acquired streams so failed logger startup can prove they were closed."""

        stream = original_open(path, *args, **kwargs)
        opened.append(stream)
        return stream
    monkeypatch.setattr(Path, 'open', track_open)
    monkeypatch.setattr(
        'tools.run_logger.version',
        Mock(side_effect=ValueError('dependency error')),
    )

    with pytest.raises(ValueError):
        RunLogger(tmp_path / 'run', world, config, scenario, {})

    assert opened and all(stream.closed for stream in opened)


@pytest.mark.integration
def test_snapshot_or_command_nan_never_reaches_adapter(setup_data):
    """A nonfinite outgoing command must not reach actuation or advance simulation."""

    world, config, _ = setup_data
    adapter = MockAdapter(world, config, 1)

    with pytest.raises(ValueError, match='finite'):
        adapter.step({'AMR_01': (math.nan, 0, 0)}, {}, {}, {})

    assert adapter.now == 0


@pytest.mark.integration
def test_planning_candidates_are_bounded_per_tick(setup_data):
    """Pending planning must yield at the configured candidate budget per robot/tick."""

    world, config, scenario = setup_data
    scenario['tasks'] = [scenario['tasks'][0]]
    config['planning_candidates_per_tick'] = 1
    fleet = ParallelFleet(
        Graph(world),
        world,
        config,
        scenario,
        SimpleNamespace(event=lambda *args, **kwargs: None),
    )
    attempts = []

    def search(*args):
        """Yield deterministic rejected candidates to observe planning budget/restart behavior."""

        for index in range(3):
            attempts.append(index)
            yield None

        return Trajectory(args[1], fleet.graph, args[2], args[3], args[4], args[5], args[6])
    fleet.reservations.search = search

    for count in (1, 2, 3):
        fleet._assign()
        assert len(attempts) == count
        assert not fleet.reservations.plans

    fleet._assign()
    assert 'AMR_01' in fleet.reservations.plans


@pytest.mark.integration
def test_suspended_search_restarts_after_reservation_set_change(setup_data):
    """A suspended search must restart when another task changes the plan version."""

    world, config, scenario = setup_data
    scenario['tasks'] = [scenario['tasks'][0]]
    config['planning_candidates_per_tick'] = 1
    fleet = ParallelFleet(
        Graph(world),
        world,
        config,
        scenario,
        SimpleNamespace(event=lambda *args, **kwargs: None),
    )
    started = []

    def search(*args):
        """Yield deterministic rejected candidates to observe planning budget/restart behavior."""

        started.append(args[2])
        yield None
        yield None
    fleet.reservations.search = search
    fleet._assign()
    fleet.agents['AMR_02'].planned_task = 'changed'
    fleet._assign()
    assert len(started) == 2 and not fleet.reservations.plans


@pytest.mark.unit
def test_geometry_uses_configured_warehouse_dimensions():
    """Clearance calculations must consume configured dimensions rather than fixed walls."""

    assert clearance((10, 0), .4, {'size': [30, 20], 'racks': []}, []) == pytest.approx(4.6)


@pytest.mark.unit
def test_reports_are_exclusive_and_reject_nonfinite(tmp_path):
    """Evidence writes must reject replacement and nonfinite output data."""

    path = tmp_path / 'report.json'
    write_json_new(path, {'accepted': True})
    before = path.read_bytes()

    with pytest.raises(FileExistsError):
        write_json_new(path, {'accepted': False})

    assert path.read_bytes() == before

    with pytest.raises(ValueError):
        write_json_new(tmp_path / 'nan.json', {'value': math.nan})

    assert not (tmp_path / 'nan.json').exists()


@pytest.mark.unit
def test_suite_evidence_requires_runs_successful_exit_and_case_matrix(tmp_path):
    """Empty/failed/incomplete suites must not be accepted as a passing matrix."""

    path = tmp_path / 'suite.json'
    path.write_text('[]')

    with pytest.raises(ValueError):
        load_records(path)

    path.write_text(json.dumps([{'accepted': True, 'exit_code': 2}]))

    with pytest.raises(ValueError):
        load_records(path)

    with pytest.raises(ValueError):
        require_cases([{'scenario': 'demo', 'seed': 42}], {('demo', 42), ('demo', 43)})


@pytest.mark.integration
def test_scene_and_junit_acceptance_do_not_use_optimized_away_assertions(tmp_path):
    """Source identity and executed-test requirements must survive Python -O."""

    with pytest.raises(ValueError):
        require_scene_checks({'accepted': True, 'bridge_source_matches': False})

    unit = tmp_path / 'empty.xml'
    unit.write_text('<testsuites/>')

    with pytest.raises(ValueError):
        validate_junit(unit)

    command = 'from tools.evidence import require_scene_checks; require_scene_checks({"accepted": True})'
    result = subprocess.run([sys.executable, '-O', '-c', command], cwd=ROOT, capture_output=True)
    assert result.returncode != 0 and b'ValueError' in result.stderr


@pytest.mark.unit
def test_launcher_rejects_missing_executable_and_occupied_port(tmp_path, monkeypatch):
    """Launch preflight must fail without altering an existing port owner."""

    with pytest.raises(FileNotFoundError):
        validate_launch(tmp_path, 23000)

    executable = tmp_path / SIMULATOR_EXECUTABLE
    executable.write_text('#!/bin/sh\nexit 0\n')
    executable.chmod(0o755)
    connection = Mock()
    connection.__enter__ = Mock(return_value=connection)
    connection.__exit__ = Mock(return_value=False)
    monkeypatch.setattr(
        'tools.with_sim.socket.create_connection',
        lambda *args, **kwargs: connection,
    )

    with pytest.raises(RuntimeError, match='will not stop'):
        validate_launch(tmp_path, 23000)


@pytest.mark.unit
def test_launcher_cleanup_uses_only_owned_group(monkeypatch):
    """Cleanup signals must target only the recorded child process group."""

    process = Mock(pid=12345)
    if os.name == "nt":
        process.poll.return_value = None
        kill_tree = Mock(return_value=SimpleNamespace(returncode=0))
        monkeypatch.setattr(subprocess, "run", kill_tree)
        stop_owned_simulator(process)
        assert kill_tree.call_args.args[0] == ["taskkill.exe", "/PID", "12345", "/T", "/F"]
        process.wait.assert_called_once()
        return

    signals = []

    def kill_group(pid, value):
        """Record cleanup signals and model the owned group disappearing after termination."""

        signals.append((pid, value))

        if value == 0:
            raise ProcessLookupError()
    monkeypatch.setattr('tools.with_sim.os.killpg', kill_group)
    stop_owned_simulator(process)
    assert all(pid == process.pid for pid, _ in signals)
    process.wait.assert_called_once()


@pytest.mark.integration
def test_finalization_errors_still_close_dashboard(monkeypatch, tmp_path):
    """Logging/stream failures must preserve the primary error and still close HTTP state."""

    adapter = Mock()
    adapter.manifest.return_value = {}
    adapter.read.return_value = (.05, {f'AMR_{i:02}': [0., 0., 0.] for i in range(1, 4)})
    log = Mock()
    log.finish.side_effect = ValueError('primary finish failure')
    log.close.side_effect = OSError('stream close failure')
    dashboard = Mock()
    monkeypatch.setattr(main, 'create_adapter', lambda *args: adapter)
    monkeypatch.setattr(main, 'RunLogger', lambda *args: log)
    monkeypatch.setattr(main, 'Dashboard', lambda *args: dashboard)
    args = main.parser().parse_args(
        [
            '--backend',
            'mock',
            '--duration',
            '.05',
            '--dashboard',
            '8080',
            '--output',
            str(tmp_path / 'run'),
        ],
    )

    with pytest.raises(ValueError, match='primary finish failure') as caught:
        main.run(args)

    adapter.stop.assert_called_once()
    dashboard.close.assert_called_once()
    assert any('stream close failure' in note for note in caught.value.__notes__)


@pytest.mark.unit
def test_scene_updater_changes_code_only(monkeypatch):
    """Code-only update must save the scene without rewriting geometry/camera/model."""

    adapter = Mock()
    adapter.sim.getIntProperty.return_value = 2
    adapter.sim.getStringProperty.return_value = (ROOT / 'simulation/scripts/fleet_bridge.lua').read_text(encoding="utf-8")
    monkeypatch.setattr(update_scene, 'CoppeliaSimAdapter', lambda *args: adapter)
    update_scene.update_scene(23020)
    adapter.sim.setStringProperty.assert_called_once()
    adapter.sim.saveScene.assert_called_once()
    adapter.sim.setObjectPosition.assert_not_called()
    adapter.sim.setObjectOrientation.assert_not_called()
    adapter.sim.saveModel.assert_not_called()
    adapter.stop.assert_called_once()
