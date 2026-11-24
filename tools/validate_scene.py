"""Verify saved bridge identity, idle behavior and simulation-time watchdog."""

from pathlib import Path
import argparse
import json
import math
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adapters.coppeliasim_adapter import CoppeliaSimAdapter
from config.validation import load_json, validate_scene_configuration
from tools.evidence import default_report_path, require_scene_checks, write_json_new

WATCHDOG_TEST_SPEED_MPS = .65
IDLE_STEPS = 10
STALE_STEPS = 20
# Different test fixtures exercise both growth and shrinkage of the same native handle.
OBSTACLE_TEST_RADII_M = (0.55, 0.25)


def validate_scene(port: int, report_path: Path) -> dict:
    """Validate saved bridge source, repeated configure, idle and watchdog behavior.

    Args:
        port: Existing simulator localhost RPC port.
        report_path: New JSON output path; historical evidence is never replaced.

    Returns:
        Accepted report including scene identity, active-count and watchdog results.

    Raises:
        FileExistsError: If report_path already exists.
        ValueError: For source mismatch or failed active-count/idle/watchdog checks.
        Exception: RPC failures propagate after adapter cleanup.

    This tool owns simulation stepping during its test, not a concurrent fleet.
    The watchdog age uses simulation seconds, while RPC waits use wall-clock time.
    """

    if report_path.exists():
        raise FileExistsError(f"Report exists: {report_path}")

    world = load_json(ROOT / "config/warehouse.json")
    config = load_json(ROOT / "config/robots.json")
    validate_scene_configuration(world, config, 3)
    adapter = CoppeliaSimAdapter(world, config, 3, port)

    try:
        source = (ROOT / "simulation/scripts/fleet_bridge.lua").read_text(encoding="utf-8")

        if adapter.sim.getStringProperty(adapter.bridge, "code") != source:
            raise ValueError("Saved scene bridge differs from Lua source; update scene first")

        for count in (3, 10, 3):
            adapter.sim.callScriptFunction("configure", adapter.bridge, count, config)
            snapshot = adapter.sim.callScriptFunction("snapshot", adapter.bridge)

            if len(snapshot["robots"]) != count:
                raise ValueError("Repeated bridge configure returned the wrong robot count")

        obstacle_handle = adapter.sim.getObject("/Warehouse/Obstacle")
        for radius_m in OBSTACLE_TEST_RADII_M:
            adapter.set_obstacle({"x": 0, "y": 0, "radius_m": radius_m})
            _, shape_type, dimensions = adapter.sim.getShapeGeomInfo(obstacle_handle)
            if shape_type != adapter.sim.primitiveshape_cylinder or not all(
                math.isclose(size_m, 2 * radius_m, rel_tol=1e-6) for size_m in dimensions[:2]
            ):
                raise ValueError("Native obstacle geometry differs from scenario radius")
        adapter.set_obstacle(None)
        adapter.set_rendering(False)
        adapter.start()
        _, initial = adapter.read()

        for _ in range(IDLE_STEPS):
            adapter.sim.step()

        _, idle = adapter.read()

        if idle != initial:
            raise ValueError("Saved scene must stay idle without controller")

        adapter.sim.callScriptFunction(
            'apply',
            adapter.bridge,
            {'AMR_01': [WATCHDOG_TEST_SPEED_MPS, 0, 0]},
            {},
            {},
            {},
        )

        for _ in range(STALE_STEPS):
            adapter.sim.step()

        _, stopped = adapter.read()
        travel_m = stopped["AMR_01"][0] - initial["AMR_01"][0]

        for _ in range(IDLE_STEPS):
            adapter.sim.step()

        _, later = adapter.read()
        max_travel_m = WATCHDOG_TEST_SPEED_MPS * (config["command_timeout_s"] + config["dt_s"])

        if not 0 < travel_m <= max_travel_m or later["AMR_01"] != stopped["AMR_01"]:
            raise ValueError("Simulation-time watchdog failed to stop stale commands")

        report = {
            "obstacle_cylinder_radii_m": list(OBSTACLE_TEST_RADII_M),
            "accepted": True, "bridge_source_matches": True, "reconfigure_robot_counts": [3, 10, 3], "idle_without_controller": True,
            "watchdog_stops_stale_command": True, "watchdog_travel_m": travel_m,
            "config_timeout_s": config["command_timeout_s"], "software": adapter.manifest(),
        }
        require_scene_checks(report)
        write_json_new(report_path, report)
        return report
    finally:
        adapter.stop()


def main() -> None:
    """Parse scene-check CLI and write/print a newly validated JSON report.

    Returns:
        None on success; validation exceptions propagate rather than writing PASS.
    """

    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", type=int, default=23000)
    parser.add_argument("--port", dest="named_port", type=int)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    report = validate_scene(args.named_port or args.port, args.report or default_report_path("scene_checks"))
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
