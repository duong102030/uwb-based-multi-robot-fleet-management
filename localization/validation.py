"""Finite state checks at localization, sensor and motion integration boundaries."""

from dataclasses import replace
import math

from localization.ground_truth import Pose

POSE_NUMERIC_FIELDS = ("x", "y", "yaw", "measured_s", "received_s", "uncertainty_m")


def is_finite_pose(pose: Pose, now_s: float) -> bool:
    """Check numerical fields and timestamp ordering without changing validity.

    Args:
        pose: Pose in world meters/radians, including simulation-time metadata.
        now_s: Current simulation timestamp in seconds.

    Returns:
        Whether fields are finite, validity is boolean, uncertainty is nonnegative
        and 0 <= measured_s <= received_s <= now_s + timestamp tolerance.
        A numerically well-formed pose may still carry valid=False.
    """

    values = [getattr(pose, field) for field in POSE_NUMERIC_FIELDS]

    return (
        all(type(value) in (int, float) and math.isfinite(value) for value in values)
        and type(pose.valid) is bool
        and 0 <= pose.measured_s <= pose.received_s <= now_s + 1e-8
        and pose.uncertainty_m >= 0
    )


def invalid_pose_snapshot(previous: Pose | None, home_xy: tuple, now_s: float) -> Pose:
    """Create an invalid, finite display snapshot without truth correction.

    Args:
        previous: Last selected pose, reused only if numerically well formed.
        home_xy: Known parking (world_x_m, world_y_m) fallback for display.
        now_s: Current simulation seconds.

    Returns:
        Pose with valid=False and source INVALID; never navigation feedback.
    """

    # Reuse only an estimate or configured home; valid=False prevents this display fallback driving
    # motion.
    if previous is not None and is_finite_pose(previous, now_s):
        return replace(previous, valid=False, source="INVALID")

    return Pose(*home_xy, 0., now_s, now_s, "INVALID", valid=False)


def validate_snapshot(now_s: float, poses: dict, robot_ids: set[str]) -> None:
    """Validate simulator snapshot shape, IDs and numerical values.

    Args:
        now_s: Nonnegative finite simulation timestamp.
        poses: Robot ID to world [x_m, y_m, yaw_rad].
        robot_ids: Exactly the configured set of active IDs.

    Raises:
        ValueError: For invalid time, robot set or nonfinite/malformed pose vectors.
    """

    if type(now_s) not in (int, float) or not math.isfinite(now_s) or now_s < 0:
        raise ValueError("Invalid simulation timestamp")
    if set(poses) != robot_ids:
        raise ValueError("Snapshot robot IDs differ from configured fleet")

    for pose in poses.values():
        if len(pose) != 3 or not all(type(v) in (int, float) and math.isfinite(v) for v in pose):
            raise ValueError("Snapshot must contain finite world XY/yaw vectors")


def validate_commands(commands: dict) -> None:
    """Validate outgoing world-velocity vector shape and finiteness.

    Args:
        commands: Robot ID to [vx_mps, vy_mps, yaw_rate_radps].

    Raises:
        ValueError: For a vector of wrong length or with nonfinite components.

    This validates vectors, not reservation ownership or physical feasibility.
    """

    for command in commands.values():
        if (
            len(command) != 3
            or not all((type(v) in (int, float) and math.isfinite(v) for v in command))
        ):
            raise ValueError("Motion commands must be finite world velocity vectors")
