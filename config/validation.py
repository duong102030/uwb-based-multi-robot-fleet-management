"""Validate effective SI configuration before simulator or file side effects.

Robot overrides remain shallow: a nested motion override must be complete. This
preserves the established override contract without silently changing brake data.
"""

from pathlib import Path
import json
import math

import numpy as np

from planning.astar import astar
from planning.graph import Graph


MOTION_KEYS = (
    "empty_mass_kg", "max_payload_kg", "drive_force_n", "brake_force_n",
    "emergency_brake_force_n", "loaded_max_speed_mps",
    "service_deceleration_mps2", "emergency_deceleration_mps2",
    "friction_coefficient", "max_jerk_mps3",
)
POSITIVE_ROBOT_KEYS = (
    "radius_m", "max_speed_mps", "acceleration_mps2", "arrival_tolerance_m",
    "localization_timeout_s", "heartbeat_timeout_s", "command_timeout_s",
    "wheel_radius_m", "half_length_m", "half_width_m", "dt_s",
    "reaction_time_s", "time_headway_s", "tracking_envelope_m",
    "max_parallel_uncertainty_m", "reservation_sample_s", "departure_slot_s",
    "planning_horizon_s", "phase_slew_per_s", "coordination_deceleration_mps2",
    "tracking_gain",
)


def require_number(
    value: object,
    name: str,
    minimum: float = 0.,
    *,
    positive: bool = False,
) -> float:
    """Return a finite numeric value or raise ValueError; reject booleans."""

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")

    if not math.isfinite(value) or value < minimum or (positive and value == minimum):
        relation = ">" if positive else ">="
        raise ValueError(f"{name} must be finite and {relation} {minimum}")

    return float(value)


def require_probability(value: object, name: str) -> None:
    """Validate a probability in [0, 1]."""

    if require_number(value, name) > 1:
        raise ValueError(f"{name} must be <= 1")


def reject_json_constant(value: str) -> None:
    """Reject JSON extensions NaN/Infinity rather than passing them to control."""

    raise ValueError(f"Nonfinite JSON constant: {value}")


def parse_finite_float(value: str) -> float:
    """Reject overflow literals such as 1e999 as well as named nonfinite constants."""

    return require_number(float(value), "JSON float", -math.inf)


def load_json(path: Path) -> dict:
    """Load a strict JSON object; reject nonfinite literals and non-object roots."""

    data = json.loads(
        path.read_text(encoding="utf-8"),
        parse_constant=reject_json_constant,
        parse_float=parse_finite_float,
    )

    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object: {path}")

    return data


def validate_motion_config(config: dict) -> None:
    """Validate the complete force/mass/traction configuration.

    Args:
        config: Effective robot config; motion must contain every MOTION_KEYS entry.

    Raises:
        ValueError: For missing fields, nonfinite or out-of-range profile values.

    Does not deep-merge overrides or provide fallback mass/braking values.
    """

    motion = config.get("motion")

    if not isinstance(motion, dict) or set(MOTION_KEYS) - motion.keys():
        raise ValueError("motion must contain the complete configured motion profile")

    for key in MOTION_KEYS:
        require_number(motion[key], f"motion.{key}", positive=key != "max_payload_kg")

    require_number(config.get("max_speed_mps"), "max_speed_mps", positive=True)
    require_number(config.get("acceleration_mps2"), "acceleration_mps2", positive=True)


def validate_localization_config(localization: dict) -> None:
    """Validate estimator mode, noise, timing and optional NLOS settings.

    Args:
        localization: Scenario localization object; omitted optional values retain
            the established simulator defaults.

    Raises:
        ValueError: For unsupported mode, invalid finite bounds or probabilities.
    """

    if localization.get("mode") not in {"L0", "L1", "L2", "L3"}:
        raise ValueError("Unknown localization mode")

    for key in ("sigma_m", "delay_s", "nlos_bias_m", "outlier_m"):
        require_number(localization.get(key, 0), f"localization.{key}")

    require_number(localization.get("update_s", .1), "localization.update_s", positive=True)
    require_number(localization.get("max_uncertainty_m", .25), "max_uncertainty_m", positive=True)

    for key in ("dropout", "outlier_probability"):
        require_probability(localization.get(key, 0), f"localization.{key}")


def validate_transport_config(transport: dict) -> None:
    """Validate simulated protocol delay and loss/duplicate probabilities."""

    require_number(transport.get("delay_s", 0), "transport.delay_s")

    for key in ("loss", "duplicate"):
        require_probability(transport.get(key, 0), f"transport.{key}")


def validate_configuration(world: dict, config: dict, scenario: dict) -> None:
    """Reject invalid effective configuration before adapter/file side effects.

    Args:
        world: Warehouse world-geometry, graph, station, zone and anchor configuration.
        config: Effective SI robot configuration after shallow scenario overrides.
        scenario: Scenario timing, robot/task, localization and transport settings.

    Raises:
        ValueError: If a confirmed numeric bound, enum, reference or route is invalid.
        KeyError: If a required configuration field is absent.
        TypeError: If structural values cannot be consumed as their required shapes.

    Does not merge nested overrides, change thresholds, connect to the simulator
    or rewrite configuration. Runner retains the effective config in manifests.
    """

    count = scenario.get("robots")

    if type(count) is not int or not 1 <= count <= 10:
        raise ValueError("Robot count must be an integer in 1..10")
    if scenario.get("coordination", "atomic") not in {"atomic", "timed"}:
        raise ValueError("coordination must be atomic or timed")
    if (
        type(config.get('planning_candidates_per_tick', 4)) is not int
        or config.get('planning_candidates_per_tick', 4) < 1
    ):
        raise ValueError("planning_candidates_per_tick must be a positive integer")

    validate_motion_config(config)

    for key in POSITIVE_ROBOT_KEYS:
        require_number(config.get(key), key, positive=True)

    for key in ("safety_margin_m", "tag_height_m"):
        require_number(config.get(key), key)

    footprint = config.get("footprint", [])

    if len(footprint) != 2:
        raise ValueError("footprint must contain length/width in meters")

    for value in footprint:
        require_number(value, "footprint", positive=True)

    if config["radius_m"] < math.hypot(*footprint) / 2:
        raise ValueError("radius_m must enclose footprint")

    size = world.get("size", [])

    if len(size) != 2:
        raise ValueError("warehouse.size must contain width/height")

    for value in size:
        require_number(value, "warehouse.size", positive=True)

    for node in world["nodes"].values():
        for axis, extent in zip(("x", "y"), size):
            coordinate = require_number(node[axis], f"node.{axis}", -extent / 2)

            if coordinate > extent / 2:
                raise ValueError("Node outside warehouse bounds")

    for edge in world["edges"]:
        require_number(edge["speed_limit_mps"], "edge.speed_limit_mps", positive=True)

    for zone in world["zones"].values():
        require_number(zone["half_size"], "zone.half_size", positive=True)

        if zone["node"] not in world["nodes"]:
            raise ValueError("Unknown zone node")

    for anchor in world["anchors"]:
        if len(anchor) != 3 or not all(type(v) in (int, float) and math.isfinite(v) for v in anchor):
            raise ValueError("Anchors must be finite XYZ vectors")

    if len(world["anchors"]) < 3:
        raise ValueError("At least three anchors are required")

    anchor_xy = np.asarray(world["anchors"], dtype=float)[:, :2]

    if np.linalg.matrix_rank(anchor_xy[1:] - anchor_xy[0]) < 2:
        raise ValueError("Anchor XY geometry must have rank two")

    for rack in world["racks"]:
        if len(rack["size"]) != 3:
            raise ValueError("Rack size must contain three dimensions")

        for dimension in rack["size"]:
            require_number(dimension, "rack.size", positive=True)

        for axis in ("x", "y"):
            require_number(rack[axis], f"rack.{axis}", -math.inf)

    for zone in world["zones"].values():
        for axis in ("x", "y"):
            require_number(zone[axis], f"zone.{axis}", -math.inf)

    require_number(scenario.get("duration_s"), "duration_s", positive=True)
    require_number(scenario.get("service_s"), "service_s")

    if type(scenario.get("seed")) is not int:
        raise ValueError("seed must be an integer")

    if "edge_speed_mps" in scenario:
        require_number(scenario["edge_speed_mps"], "edge_speed_mps", positive=True)

    for key in ("interactive", "expected_fault"):
        if key in scenario and type(scenario[key]) is not bool:
            raise ValueError(f"{key} must be boolean")

    validate_localization_config(scenario["localization"])
    validate_transport_config(scenario["transport"])

    graph = Graph(world)
    robot_ids = {f"AMR_{i:02}" for i in range(1, count + 1)}

    for robot_id in robot_ids:
        graph.resolve(f"Home_{robot_id[-2:]}")

    task_ids = set()

    for task in scenario["tasks"]:
        task_id = task.get("id")

        if not isinstance(task_id, str) or not 1 <= len(task_id) <= 80 or task_id in task_ids:
            raise ValueError("Invalid or duplicate task IDs")

        task_ids.add(task_id)
        robot_id = task.get("robot")

        if robot_id is not None and (not isinstance(robot_id, str) or robot_id not in robot_ids):
            raise ValueError("Task assigned to unavailable robot")

        payload = require_number(task.get("payload_kg", 0), "payload_kg")

        if payload > config["motion"]["max_payload_kg"]:
            raise ValueError("Payload outside configured capacity")
        if not isinstance(task.get("stops"), list) or not 1 <= len(task["stops"]) <= 12:
            raise ValueError("Task must contain 1–12 stops")
        if any(not isinstance(stop, str) for stop in task["stops"]):
            raise ValueError("Task stops must be node/station names")

        for rid in ([robot_id] if robot_id else sorted(robot_ids)):
            previous = f"Home_{rid[-2:]}"

            for stop in task["stops"] + [previous]:
                astar(graph, previous, stop)
                previous = graph.resolve(stop)

    obstacle = scenario.get("obstacle")

    if obstacle:
        for key in ("x", "y"):
            require_number(obstacle[key], f"obstacle.{key}", -max(size))

        for key in ("start_s", "end_s"):
            require_number(obstacle[key], f"obstacle.{key}")

        require_number(obstacle["radius_m"], "obstacle.radius_m", positive=True)

        if obstacle["end_s"] <= obstacle["start_s"]:
            raise ValueError("Obstacle end must follow start")

    fault = scenario.get("heartbeat_fault")

    if (
        fault
        and (fault.get('robot') not in robot_ids or fault.get('when_in_zone') not in world['zones'])
    ):
        raise ValueError("Invalid heartbeat fault robot/zone")


def validate_scene_configuration(world: dict, config: dict, count: int) -> None:
    """Preflight scene tools without connecting, clearing or saving simulator state."""

    scenario = {
        "name": "scene_preflight", "robots": count, "duration_s": 1., "seed": 0,
        "service_s": 0., "tasks": [], "localization": {"mode": "L0"}, "transport": {},
    }
    validate_configuration(world, config, scenario)
