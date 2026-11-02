"""Atomic-mode holonomic waypoint tracking in world XY, with kinematic stops."""

import math

# Existing proportional approach gain; meters of error map to meters/second.
APPROACH_GAIN_PER_S = 1.5
VELOCITY_DELTA_EPSILON_MPS = 1e-9


class Navigation:
    """Own the previous world-XY velocity command for acceleration-limited tracking."""

    def __init__(self, config: dict) -> None:
        """Store SI robot settings and initialize world velocity to zero."""

        self.config = config
        self.velocity = (0., 0.)

    def stop(self) -> tuple[float, float, float]:
        """Reset velocity immediately and return zero world [vx, vy, yaw_rate]."""

        self.velocity = (0., 0.)

        return (0., 0., 0.)

    def command(self, pose, target: tuple, dt: float, speed: float) -> tuple:
        """Advance waypoint tracking without accessing simulator truth.

        Args:
            pose: Valid localization pose with world x/y in meters.
            target: World (x_m, y_m) target.
            dt: Control interval in simulation seconds.
            speed: Current edge speed limit in meters/second.

        Returns:
            (world velocity [vx_mps, vy_mps, yaw_rate_radps], arrived).
            Arrival uses configured tolerance and resets velocity immediately.
        """

        delta_x_m, delta_y_m = target[0] - pose.x, target[1] - pose.y
        distance_m = math.hypot(delta_x_m, delta_y_m)

        if distance_m <= self.config['arrival_tolerance_m']:
            return self.stop(), True

        speed_limit_mps = min(speed, self.config['max_speed_mps'], APPROACH_GAIN_PER_S * distance_m)
        desired_velocity = (speed_limit_mps * delta_x_m / distance_m, speed_limit_mps * delta_y_m / distance_m)
        previous_velocity = self.velocity
        velocity_delta_mps = math.hypot(
            desired_velocity[0] - previous_velocity[0],
            desired_velocity[1] - previous_velocity[1],
        )
        # Limit the magnitude of the XY velocity change; independent axis clamps could exceed the
        # bound.
        acceleration_scale = min(
            1,
            (
                self.config['acceleration_mps2'] * dt
                / max(velocity_delta_mps, VELOCITY_DELTA_EPSILON_MPS)
            ),
        )
        self.velocity = tuple(
            (
                previous_velocity[index]
                + acceleration_scale * (desired_velocity[index] - previous_velocity[index])
            )
            for index in range(2)
        )

        return (*self.velocity, 0.), False
