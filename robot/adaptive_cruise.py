"""Conservative stationary-obstacle ACC; no subtraction of leader braking distance."""

import math

from robot.motion_profile import safe_speed, stopping_distance


class AdaptiveCruise:
    """Evaluate conservative stationary-obstacle clearance from selected poses.

    The public c attribute stores effective robot settings. Inputs use the
    simulation clock and world XY. No leader braking distance is subtracted;
    timed fleet uses this result to limit its common phase scale.
    """

    def __init__(self, config):
        """Store effective robot configuration; do not own simulator state."""

        self.c = config

    def evaluate(self, robot, direction, poses, velocities, limits, now, local_gap):
        """Compute the clearance-based speed bound and diagnostic safety distance.

        Args:
            robot: Controlled robot ID.
            direction: World-XY travel vector; only its direction is used.
            poses: Selected localization Pose records by robot ID, in meters/radians.
            velocities: World-XY command velocities by robot ID, in m/s.
            limits: Motion limits; brake is positive deceleration in m/s².
            now: Current simulation time in seconds.
            local_gap: Directional sensed body clearance in meters.

        Returns:
            Dictionary with speed_limit_mps, gap_m, leader ID or None,
            closing_speed_mps and d_safety_m. Peer measurement age and pose
            uncertainty conservatively reduce available clearance.

        Raises:
            ValueError: If the stopping-envelope inputs are invalid.
        """

        robot_speed_mps = math.hypot(*velocities.get(robot, (0.0, 0.0)))
        reaction_time_s = self.c.get('reaction_time_s', 0.25)
        clearance_margin_m = self.c['safety_margin_m']
        robot_pose = poses[robot]

        forward_gap_m = local_gap
        leader_id = None
        closing_speed_mps = 0.0

        direction_magnitude = math.hypot(*direction)

        if direction_magnitude > 1e-09:
            ux, uy = (direction[0] / direction_magnitude, direction[1] / direction_magnitude)

            for peer_id, peer_pose in poses.items():
                if peer_id == robot:
                    continue

                peer_dx_m, peer_dy_m = (peer_pose.x - robot_pose.x, peer_pose.y - robot_pose.y)
                along_distance_m = peer_dx_m * ux + peer_dy_m * uy
                lateral_distance_m = abs(peer_dx_m * uy - peer_dy_m * ux)
                corridor_radius_m = 2 * self.c['radius_m'] + robot_pose.uncertainty_m + peer_pose.uncertainty_m

                if along_distance_m <= 0 or lateral_distance_m >= corridor_radius_m:
                    continue

                # Intersect the swept corridor, rather than comparing center distance alone.
                peer_clearance_m = (
                    along_distance_m
                    - math.sqrt(
                        max(
                            0.0,
                            (
                                corridor_radius_m * corridor_radius_m
                                - lateral_distance_m * lateral_distance_m
                            ),
                        ),
                    )
                )

                # Conservatively consume gap during peer measurement age.
                peer_clearance_m -= robot_speed_mps * max(0.0, now - peer_pose.measured_s)

                if peer_clearance_m < forward_gap_m:
                    forward_gap_m = peer_clearance_m
                    leader_id = peer_id
                    peer_velocity = velocities.get(peer_id, (0.0, 0.0))
                    closing_speed_mps = robot_speed_mps - (peer_velocity[0] * ux + peer_velocity[1] * uy)

        clearance_margin_m += robot_pose.uncertainty_m
        speed_limit_mps = safe_speed(forward_gap_m, limits['brake'], reaction_time_s, clearance_margin_m)

        time_headway_s = self.c.get('time_headway_s', 0.8)

        if leader_id:
            speed_limit_mps = min(speed_limit_mps, max(0.0, (forward_gap_m - clearance_margin_m) / time_headway_s))

        return {
            'speed_limit_mps': speed_limit_mps,
            'gap_m': forward_gap_m,
            'leader': leader_id,
            'closing_speed_mps': closing_speed_mps,
            'd_safety_m': stopping_distance(robot_speed_mps, limits['brake'], reaction_time_s, clearance_margin_m),
        }
