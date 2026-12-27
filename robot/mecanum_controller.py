"""Pure kinematic mecanum transforms; wheel joints are animation, not torque control."""

import math


class MecanumController:
    """X roller layout, wheel order FL FR RL RR; rad/s."""

    def __init__(self, radius, half_length, half_width):
        """Store wheel radius r and combined half-extents k in meters.

        Args:
            radius: Wheel radius in meters.
            half_length: Body longitudinal half-extent in meters.
            half_width: Body lateral half-extent in meters.
        """

        self.r = radius
        self.k = half_length + half_width

    def wheels(self, vx, vy, wz):
        """Map body-frame velocity to X-roller wheel angular velocities.

        Args:
            vx: Body longitudinal velocity in m/s.
            vy: Body lateral velocity in m/s.
            wz: Body yaw rate in rad/s.

        Returns:
            Four wheel rates [FL, FR, RL, RR] in rad/s.
        """

        return [
            (vx - vy - self.k * wz) / self.r,
            (vx + vy + self.k * wz) / self.r,
            (vx + vy - self.k * wz) / self.r,
            (vx - vy + self.k * wz) / self.r,
        ]

    def body(self, w):
        """Recover body velocity from [FL, FR, RL, RR] wheel rates in rad/s.

        Args:
            w: Four wheel angular velocities in FL/FR/RL/RR order.

        Returns:
            Body (vx_mps, vy_mps, yaw_rate_radps).
        """

        a, b, c, d = w

        return (
            self.r * (a + b + c + d) / 4,
            self.r * (-a + b + c - d) / 4,
            self.r * (-a + b - c + d) / (4 * self.k),
        )

    @staticmethod
    def world_to_body(vx, vy, yaw):
        """Rotate world-XY velocity into the robot body frame.

        Args:
            vx: World x velocity in m/s.
            vy: World y velocity in m/s.
            yaw: Body heading in world radians.

        Returns:
            Body (vx_mps, vy_mps), using rotation by negative yaw.
        """

        return (math.cos(yaw) * vx + math.sin(yaw) * vy, -math.sin(yaw) * vx + math.cos(yaw) * vy)
