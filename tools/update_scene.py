"""Refresh only the saved bridge source; preserve intentional scene geometry/cameras."""

from pathlib import Path
import argparse
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adapters.coppeliasim_adapter import CoppeliaSimAdapter
from config.validation import load_json, validate_scene_configuration
from tools.simulator_paths import simulator_path

SCRIPT_READY_TIMEOUT_S = 5.


def update_scene(port: int) -> None:
    """Replace Lua in a stopped saved scene, verify initialization, then save it.

    Geometry, tag positions, cameras and the standalone model are not rewritten.
    """

    world = load_json(ROOT / "config/warehouse.json")
    config = load_json(ROOT / "config/robots.json")
    validate_scene_configuration(world, config, 3)
    adapter = CoppeliaSimAdapter(world, config, 3, port)

    try:
        source = (ROOT / "simulation/scripts/fleet_bridge.lua").read_text(encoding="utf-8")
        adapter.sim.setStringProperty(adapter.bridge, "code", source)
        adapter.sim.initScript(adapter.bridge)
        deadline = time.monotonic() + SCRIPT_READY_TIMEOUT_S

        while adapter.sim.getIntProperty(adapter.bridge, "scriptState") != 2:
            if time.monotonic() > deadline:
                raise RuntimeError("Bridge did not initialize")

            time.sleep(.05)

        if adapter.sim.getStringProperty(adapter.bridge, "code") != source:
            raise RuntimeError("Bridge source differs from requested code")

        adapter.sim.saveScene(simulator_path(ROOT / "simulation/warehouse.ttt"))
        print("Saved scene bridge updated; geometry and model preserved")
    finally:
        adapter.stop()


def main() -> None:
    """Parse the existing positional/named RPC port and update saved bridge code.

    Returns:
        None on success; initialization, source identity and save errors propagate.

    This invokes update_scene, preserving model/geometry/camera state.
    """

    parser = argparse.ArgumentParser()
    parser.add_argument("port", nargs="?", type=int, default=23000)
    parser.add_argument("--port", dest="named_port", type=int)
    args = parser.parse_args()
    update_scene(args.named_port if args.named_port is not None else args.port)


if __name__ == "__main__":
    main()
