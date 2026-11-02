"""Deterministic kinematic adapter for logic tests; not simulator evidence."""


from adapters.geometry import directional_clearance
from localization.validation import validate_commands


class MockAdapter:
    """Own deterministic world poses and a simulation clock for logic checks.

    c is the effective SI robot config (legacy public attribute). read returns
    copied pose vectors; step integrates commands using configured dt_s. Ideal
    sensor generation uses poses and geometry, never repairing localization.
    This backend does not validate CoppeliaSim geometry or physical dynamics.
    """

    name = 'mock'

    def __init__(self, world: dict, config: dict, count: int) -> None:
        """Initialize robot world poses at configured parking nodes.

        Args:
            world: Warehouse geometry and Home_XX nodes.
            config: Effective SI robot configuration.
            count: Prevalidated active robot count.

        Raises:
            KeyError: If an active home node is absent.
        """

        self.world = world
        self.c = config
        self.now = 0.0
        self.poses = {}

        # Home nodes and robot IDs share the same suffix, matching the saved scene contract.
        for i in range(1, count + 1):
            home_node = world['nodes'][f'Home_{i:02}']
            self.poses[f'AMR_{i:02}'] = [home_node['x'], home_node['y'], 0.0]

        self.obstacle = None

    def start(self) -> None:
        """No external resources are needed by the logic-only adapter."""

        pass

    def read(self) -> tuple[float, dict]:
        """Return simulation seconds and copied world [x_m, y_m, yaw_rad] vectors.

        Returns:
            (simulation_time_s, {robot_id: pose_list}); caller edits do not change state.
        """

        # Copy each pose vector so consumers cannot mutate the adapter's integration state.
        return (self.now, {robot_id: list(robot_pose) for robot_id, robot_pose in self.poses.items()})

    def sensing(self, robot: str, command: tuple | list) -> float:
        """Generate ideal geometric body clearance along the world command.

        Args:
            robot: Active robot ID.
            command: World [vx_mps, vy_mps, yaw_rate_radps].

        Returns:
            Clearance in meters; no simulator/native sensor fidelity is implied.
        """

        # Use adapter poses for ideal sensing; keep localization estimates independent.
        return directional_clearance(
            self.poses[robot],
            command,
            self.c['radius_m'],
            self.world,
            [peer_pose for peer_id, peer_pose in self.poses.items() if peer_id != robot],
            self.obstacle,
        )

    def step(self, commands: dict, status: dict, zones: dict, estimates: dict) -> None:
        """Integrate world velocity by configured dt_s and advance simulation time.

        Args:
            commands: Robot ID to world [vx_mps, vy_mps, yaw_rate_radps].
            status: Display labels, unused by mock motion.
            zones: Display zone records, unused by mock motion.
            estimates: Comparison markers, unused by mock motion.

        Raises:
            ValueError: For malformed/nonfinite command vectors.
            KeyError: If a command targets an unknown robot.
        """

        # Reject all malformed vectors before mutating any robot pose in this tick.
        validate_commands(commands)
        dt_s = self.c['dt_s']

        # Integrate world-frame components directly; body-frame rotation belongs to wheel mapping.
        for robot_id, world_velocity_command in commands.items():
            robot_pose = self.poses[robot_id]
            robot_pose[0] += world_velocity_command[0] * dt_s
            robot_pose[1] += world_velocity_command[1] * dt_s
            robot_pose[2] += world_velocity_command[2] * dt_s

        # Advance simulation time once for the whole fleet, independent of robot count or wall time.
        self.now += dt_s

    def set_obstacle(self, value: dict | None) -> None:
        """Set or clear the scenario obstacle used by ideal sensing.

        Args:
            value: World x/y/radius_m obstacle record, or None.
        """

        self.obstacle = value

    def stop(self) -> None:
        """The mock adapter has no external resources to release."""

        pass

    def manifest(self) -> dict:
        """Identify this evidence as mock, never as CoppeliaSim validation."""

        return {
            'backend': 'mock',
            'local_safety_sensor_model': 'ideal_geometry',
            'motion': 'kinematic',
            'dt_s': self.c['dt_s'],
        }
