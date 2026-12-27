"""Ideal local sensing and circle clearance in warehouse world XY meters."""

import math

from robot.safety_controller import circle_rect_clearance

SENSOR_STEP_M = .04
SENSOR_HORIZON_M = 8.
# Legacy finite sentinel for an undefined travel direction; it is not a measured 99 m range.
STATIONARY_CLEARANCE_M = 99.


def warehouse_half_extents(world: dict) -> tuple[float, float]:
    """Return centered warehouse X/Y half extents from the geometry source of truth."""

    return world["size"][0] / 2, world["size"][1] / 2


def clearance(pose, radius: float, world: dict, others, obstacle=None) -> float:
    """Compute signed body clearance using ideal world-XY geometry.

    Args:
        pose: World [x_m, y_m, ...] circle center.
        radius: Body enclosing radius in meters.
        world: Centered warehouse size and axis-aligned rack geometry.
        others: Peer world pose vectors, using the same radius.
        obstacle: World x/y/radius_m record, or None.

    Returns:
        Minimum signed clearance in meters; negative indicates overlap.
    """

    x_m, y_m = pose[:2]
    # Walls enclose a warehouse centered at world origin; subtract body radius for surface gap.
    half_x_m, half_y_m = warehouse_half_extents(world)
    values = [half_x_m - abs(x_m) - radius, half_y_m - abs(y_m) - radius]
    values.extend(circle_rect_clearance(x_m, y_m, radius, rack) for rack in world["racks"])
    # Peer geometry assumes the same configured enclosing radius for every active robot.
    values.extend(math.hypot(x_m - peer[0], y_m - peer[1]) - 2 * radius for peer in others)

    if obstacle:
        values.append(
            math.hypot(x_m - obstacle['x'], y_m - obstacle['y']) - radius - obstacle['radius_m'],
        )

    return min(values)


def directional_clearance(pose, command, radius, world, others, obstacle=None) -> float:
    """Sweep a body along the world-XY command direction for ideal sensing.

    Args:
        pose: Current world [x_m, y_m, ...].
        command: World [vx_mps, vy_mps, yaw_rate_radps].
        radius: Enclosing body radius in meters.
        world: Centered warehouse geometry in meters.
        others: Peer world pose vectors.
        obstacle: World x/y/radius_m record, or None.

    Returns:
        Conservative sampled free travel in meters, capped at SENSOR_HORIZON_M.
        A stationary command returns STATIONARY_CLEARANCE_M as a sentinel.
        These truth-derived geometric readings generate sensors, not localization.
    """

    # Only commanded translation selects the sweep direction; yaw rate alone has no XY ray.
    speed_mps = math.hypot(command[0], command[1])

    if speed_mps < 1e-9:
        return STATIONARY_CLEARANCE_M

    unit_x, unit_y = command[0] / speed_mps, command[1] / speed_mps

    # Sweep the enclosing circle, not a point ray, to account for the full robot footprint.
    for index in range(round(SENSOR_HORIZON_M / SENSOR_STEP_M) + 1):
        distance_m = index * SENSOR_STEP_M
        sample = (pose[0] + unit_x * distance_m, pose[1] + unit_y * distance_m)

        if clearance(sample, radius, world, others, obstacle) <= 0:
            # Back off one sample so the first overlap is never reported as free travel.
            return max(0., distance_m - SENSOR_STEP_M)

    return SENSOR_HORIZON_M
