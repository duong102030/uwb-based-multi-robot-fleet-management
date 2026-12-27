"""Validated fleet runner; the main thread exclusively owns simulation stepping."""

from datetime import datetime, timezone
from pathlib import Path
import argparse
import importlib
import json
import sys
import time

from config.validation import load_json, validate_configuration
from fleet.fleet_manager import FleetManager
from fleet.parallel_fleet import ParallelFleet
from localization.validation import validate_commands, validate_snapshot
from planning.graph import Graph
from tools.dashboard import Dashboard
from tools.run_logger import RunLogger

ROOT = Path(__file__).resolve().parent
ADAPTER_MODULES = {
    "mock": ("adapters.mock_adapter", "MockAdapter"),
    "coppelia": ("adapters.coppeliasim_adapter", "CoppeliaSimAdapter"),
}


def create_adapter(backend: str, world: dict, config: dict, count: int, port: int):
    """Load only the selected backend without importing simulator code for mock.

    Args:
        backend: mock or coppelia from the CLI backend selection.
        world: Prevalidated warehouse configuration.
        config: Effective prevalidated SI robot configuration.
        count: Active robot count.
        port: Local simulator RPC port, unused by mock.

    Returns:
        A newly owned backend adapter; run is responsible for lifecycle cleanup.

    Raises:
        KeyError: If backend is not registered.
        Exception: Backend import/construction failures propagate.
    """

    # Load the optional simulator dependency only when its backend is selected.
    module_name, class_name = ADAPTER_MODULES[backend]
    adapter_class = getattr(importlib.import_module(module_name), class_name)

    if backend == "mock":
        return adapter_class(world, config, count)

    return adapter_class(world, config, count, port)


def run(args: argparse.Namespace) -> int:
    """Run a validated scenario and close all acquired resources on every exit.

    Returns:
        0 for acceptance, 2 for a completed but rejected run.
    Raises:
        ValueError: For invalid input before constructing an adapter.
        BaseException: The original startup/runtime error after cleanup.
    """

    # Preflight runs before acquiring simulator resources or creating a run output directory.
    world = load_json(ROOT / "config/warehouse.json")
    config = load_json(ROOT / "config/robots.json")

    scenario_path = Path(args.scenario)

    if not scenario_path.exists():
        scenario_path = ROOT / "config/scenarios" / f"{args.scenario}.json"

    scenario = load_json(scenario_path)

    if args.seed is not None:
        scenario["seed"] = args.seed

    if args.duration is not None:
        scenario["duration_s"] = args.duration

    # Preserve shallow override semantics; validation requires complete nested objects.
    config.update(scenario.get("robot_overrides", {}))
    validate_configuration(world, config, scenario)

    if not 1 <= args.port <= 65535 or (args.dashboard is not None and not 0 <= args.dashboard <= 65535):
        raise ValueError("Invalid API/dashboard port")

    graph = Graph(world)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = Path(
        (
            args.output
            or ROOT / 'results' / f'{stamp}_{scenario['name']}_{args.backend}_s{scenario['seed']}'
        ),
    )

    # An explicit output path must not replace another run's acceptance evidence.
    if output.exists():
        raise FileExistsError(f"Run output already exists: {output}")

    adapter = None
    log = None
    fleet = None
    dashboard = None
    error = None
    metrics = None
    now_s = 0.
    obstacle = None

    robot_ids = {f"AMR_{index:02}" for index in range(1, scenario["robots"] + 1)}

    try:
        adapter = create_adapter(args.backend, world, config, scenario["robots"], args.port)

        log = RunLogger(output, world, config, scenario, adapter.manifest())
        fleet_class = ParallelFleet if scenario.get("coordination") == "timed" else FleetManager
        fleet = fleet_class(graph, world, config, scenario, log)

        if args.dashboard != 0:
            dashboard = Dashboard(args.dashboard)

        if args.backend == "coppelia":
            adapter.set_rendering(args.realtime or args.render)

        adapter.start()

        while True:
            # Use simulation time for data age; wall time only paces execution.
            snapshot_s, truth = adapter.read()
            validate_snapshot(snapshot_s, truth, robot_ids)

            if snapshot_s < now_s:
                raise ValueError("Simulation time moved backwards")

            now_s = snapshot_s

            if now_s >= scenario["duration_s"]:
                break

            spec = scenario.get("obstacle")
            active = spec if spec and spec["start_s"] <= now_s < spec["end_s"] else None

            if active != obstacle:
                adapter.set_obstacle(active)
                obstacle = active
                log.event(now_s, "OBSTACLE_ON" if active else "OBSTACLE_OFF", None)

            # HTTP threads only enqueue; mutations happen before the next fleet tick.
            if dashboard:
                dashboard.drain(fleet)

            commands, status, zones, estimates = fleet.tick(adapter, truth, now_s)
            validate_commands(commands)

            # Evaluator truth is isolated from the estimates used to compute the preceding commands.
            log.observe(
                now_s,
                truth,
                fleet,
                commands,
                obstacle,
                getattr(adapter, 'native_contacts', []),
            )

            if dashboard:
                dashboard.update(now_s, truth, fleet, zones, world)

            if fleet.done and not scenario.get("interactive", False):
                break

            # Apply exactly one fleet command batch per tick; HTTP threads never step the simulator.
            adapter.step(commands, status, zones, estimates)

            if args.realtime:
                time.sleep(config["dt_s"])
    except BaseException as caught:
        # Includes interruption; cleanup below must not hide the primary exception.
        error = caught
    finally:
        # Attempt actuation shutdown before closing streams and the HTTP listener.
        if adapter is not None:
            try:
                adapter.stop()
            except BaseException as stop_error:
                if error is None:
                    error = stop_error
                else:
                    error.add_note(f"Adapter cleanup also failed: {stop_error}")

        if log is not None:
            try:
                if error is not None:
                    log.event(now_s, "RUN_ABORTED", None, reason=str(error))

                if fleet is not None:
                    metrics = log.finish(fleet, now_s, scenario.get("expected_fault", False))

                    if error is not None:
                        metrics.update(accepted=False, error=str(error))
                        (output / "metrics.json").write_text(json.dumps(metrics, indent=2, allow_nan=False))
            except BaseException as log_error:
                if error is None:
                    error = log_error
                else:
                    error.add_note(f"Run logging also failed: {log_error}")
            finally:
                try:
                    log.close()
                except BaseException as close_error:
                    if error is None:
                        error = close_error
                    else:
                        error.add_note(f"Stream cleanup also failed: {close_error}")

        if dashboard is not None:
            try:
                dashboard.close()
            except BaseException as dashboard_error:
                if error is None:
                    error = dashboard_error
                else:
                    error.add_note(f"Dashboard cleanup also failed: {dashboard_error}")

    # A late cleanup failure must leave this run rejected even if task metrics were already saved.
    if error is not None:
        if metrics is not None:
            metrics.update(accepted=False, error=str(error))

            try:
                (output / "metrics.json").write_text(json.dumps(metrics, indent=2, allow_nan=False))
            except (OSError, ValueError) as evidence_error:
                error.add_note(f"Could not record final rejection: {evidence_error}")

        raise error

    print(
        json.dumps(
            {'results': str(output), **metrics},
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        ),
    )
    return 0 if metrics["accepted"] else 2


def parser() -> argparse.ArgumentParser:
    """Build the existing CLI with unchanged public argument names."""

    arguments = argparse.ArgumentParser(description="UWB warehouse fleet simulation")
    arguments.add_argument("--backend", choices=["coppelia", "mock"], default="coppelia")
    arguments.add_argument("--scenario", default="demo")
    arguments.add_argument("--port", type=int, default=23000)
    arguments.add_argument("--seed", type=int)
    arguments.add_argument("--duration", type=float)
    arguments.add_argument("--output")
    arguments.add_argument("--realtime", action="store_true")
    arguments.add_argument("--render", action="store_true")
    dashboard = arguments.add_mutually_exclusive_group()
    dashboard.add_argument("--dashboard", type=int, default=0, metavar="PORT")
    dashboard.add_argument("--dashboard-auto", dest="dashboard", action="store_const", const=None,
                           help="Prefer localhost:8080 and print the available listener URL")
    return arguments


if __name__ == "__main__":
    sys.exit(run(parser().parse_args()))
