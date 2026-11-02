"""Atomic-mode stop policy and reusable circle/AABB geometry in world meters."""

import math

from localization.validation import is_finite_pose


def circle_rect_clearance(x, y, r, box):
    """Return signed circle-to-axis-aligned-rectangle clearance in meters.

    Args:
        x: Circle center world x in meters.
        y: Circle center world y in meters.
        r: Circle radius in meters.
        box: Rectangle center x/y and size [width_m, height_m, ...].

    Returns:
        Euclidean distance to the rectangle minus radius; negative means overlap.
    """

    dx = max(abs(x - box['x']) - box['size'][0] / 2, 0)
    dy = max(abs(y - box['y']) - box['size'][1] / 2, 0)

    return math.hypot(dx, dy) - r


class SafetyController:
    """Apply atomic stop checks; c stores effective SI robot configuration.

    A stop zeros the kinematic command immediately. This policy does not claim
    physical load braking or transfer timed-mode fault/release semantics.
    """

    def __init__(self, config):
        """Store effective robot settings for the atomic stop envelope."""

        self.c = config

    def check(self, pose, now, command, clearance, valid_grant):
        """Return the first applicable stop reason without changing ownership.

        Args:
            pose: Selected localization pose with simulation timestamps.
            now: Current simulation time in seconds.
            command: World [vx_mps, vy_mps, yaw_rate_radps].
            clearance: Sensed directional body gap in meters.
            valid_grant: Whether the current atomic bundle token remains valid.

        Returns:
            INVALID_LOCALIZATION, LOCALIZATION_STALE, NO_VALID_GRANT, OBSTACLE,
            or None if all checks permit this command.
        """

        if not is_finite_pose(pose, now):
            return 'INVALID_LOCALIZATION'
        if not pose.valid or now - pose.measured_s > self.c['localization_timeout_s']:
            return 'LOCALIZATION_STALE'
        if not valid_grant:
            return 'NO_VALID_GRANT'

        robot_speed_mps = math.hypot(command[0], command[1])
        # Atomic mode retains its existing kinematic stop envelope, separate from timed payload
        # braking.
        stopping_distance_m = (
            (
                robot_speed_mps * robot_speed_mps / (2 * self.c['acceleration_mps2'])
                + robot_speed_mps * self.c['dt_s']
            )
            + self.c['safety_margin_m']
        )

        if robot_speed_mps > 0 and clearance < stopping_distance_m:
            return 'OBSTACLE'

        return None
