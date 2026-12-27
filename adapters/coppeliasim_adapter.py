"""Owned ZeroMQ adapter: world SI poses/velocities, main-thread-only stepping."""

from pathlib import Path
import hashlib
import json
import math
import time

from coppeliasim_zmqremoteapi_client import RemoteAPIClient
import zmq

from adapters.geometry import directional_clearance
from localization.validation import validate_commands, validate_snapshot
from tools.simulator_paths import simulator_path

ROOT = Path(__file__).resolve().parents[1]
RPC_TIMEOUT_MS = 30000
BRIDGE_READY_TIMEOUT_S = 5.
BRIDGE_READY_POLL_S = .05
SIMULATION_STOP_TIMEOUT_S = 10.
SIMULATION_STOP_POLL_S = .02
PROXIMITY_ALIGNMENT_COSINE = .7


class CoppeliaSimAdapter:
    """Own a ZeroMQ client and one saved warehouse scene connection.

    The simulation thread alone calls lifecycle, sensing and step methods.
    world is the configured world geometry; c is the effective SI robot config
    (public legacy attribute). poses/sensors/native_contacts hold the latest RPC
    snapshot. stop closes the owned client; callers must not share it across runs.
    World vectors use XY/yaw and vx/vy/yaw-rate order, in meters/radians/seconds.
    """

    name = 'coppelia'

    def __init__(
        self,
        world: dict,
        config: dict,
        count: int,
        port: int = 23000,
        scene: str | Path | None = None,
    ) -> None:
        """Load/configure a stopped saved scene and acquire the owned RPC client.

        Args:
            world: Warehouse geometry; must equal the scene's warehouse_config data.
            config: Effective SI robot configuration sent to FleetBridge.configure.
            count: Number of active robot models, prevalidated against scene capacity.
            port: Local ZeroMQ RPC port.
            scene: Optional saved scene path; defaults to simulation/warehouse.ttt.

        Raises:
            RuntimeError: If simulation is running, geometry differs, or bridge fails.
            OSError: If scene identity/path data cannot be read.
            Exception: Remote API transport/simulator failures propagate after cleanup.
        """

        self.world = world
        self.c = config
        self.count = count
        self.obstacle = None
        self.poses = {}

        self.client = RemoteAPIClient(host='127.0.0.1', port=port)
        # Bound RPC waits and avoid flushing unsent messages when this owned socket closes.
        self.client.socket.setsockopt(zmq.LINGER, 0)
        self.client.socket.setsockopt(zmq.RCVTIMEO, RPC_TIMEOUT_MS)
        self.client.socket.setsockopt(zmq.SNDTIMEO, RPC_TIMEOUT_MS)

        try:
            self.sim = self.client.require('sim')

            if self.sim.getSimulationState() != self.sim.simulation_stopped:
                raise RuntimeError('Stop simulation before starting Fleet Manager')

            # The saved scene is authoritative; unsaved GUI edits are replaced by this load.
            self.sim.loadScene(simulator_path(Path(scene or ROOT / 'simulation/warehouse.ttt')))
            scene_world = json.loads(
                self.sim.readCustomStringData(self.sim.getObject('/Warehouse'), 'warehouse_config'),
            )

            # Keep sensor/evaluator geometry consistent with the loaded scene.
            if scene_world != world:
                raise RuntimeError(
                    'warehouse.json differs from saved scene. Rebuild using tools/build_scene.py',
                )

            self.scene_path = Path(scene or ROOT / 'simulation/warehouse.ttt').resolve()
            self.bridge = self.sim.getObject('/Warehouse/FleetBridge')
            deadline = time.monotonic() + BRIDGE_READY_TIMEOUT_S

            # Retry only the bridge initialization race; all other RPC errors must propagate.
            while True:
                try:
                    self.sim.callScriptFunction('configure', self.bridge, count, config)
                    break
                except Exception as exc:
                    if 'not initialized' not in str(exc) or time.monotonic() > deadline:
                        raise

                    time.sleep(BRIDGE_READY_POLL_S)
        except BaseException:
            # Failed construction leaves run() without a reference to clean up.
            # The launcher owns the simulator process; this adapter owns only its RPC connection.
            self.client.socket.close(linger=0)
            self.client.context.term()
            raise

    def set_rendering(self, enabled: bool) -> None:
        """Remember the existing viewport setting and apply this run's preference.

        Args:
            enabled: Whether the simulator viewport should be enabled.

        stop restores the remembered setting when simulator shutdown succeeds.
        """

        self.previous_display = self.sim.getBoolParam(self.sim.boolparam_display_enabled)
        self.sim.setBoolParam(self.sim.boolparam_display_enabled, enabled)

    def start(self) -> None:
        """Enable sole-client stepping and start simulation."""

        # External stepping disables autonomous advancement; only the runner requests each tick.
        self.sim.setStepping(True)
        self.sim.startSimulation()

    def read(self) -> tuple[float, dict]:
        """Read and validate a fresh bridge snapshot without advancing simulation.

        Returns:
            (simulation_time_s, poses), where poses maps robot IDs to mutable world
            [x_m, y_m, yaw_rad] lists retained by this adapter. Also updates four
            proximity distances per robot (Sensor_1..4) and native collision pairs.

        Raises:
            ValueError: If time, IDs, pose vectors or proximity distances are invalid.
            Exception: Remote API failures propagate to the runner for cleanup.
        """

        # Obtain pose, proximity and collision data from one bridge snapshot.
        data = self.sim.callScriptFunction('snapshot', self.bridge)
        self.native_contacts = data.get('collisions', [])
        self.now = data['time']
        self.poses = {robot_id: robot_snapshot['pose'] for robot_id, robot_snapshot in data['robots'].items()}
        self.sensors = {robot_id: robot_snapshot['sensors'] for robot_id, robot_snapshot in data['robots'].items()}

        # Four sensor entries retain Sensor_1..4 order; invalid ranges must not reach ACC.
        for distances in self.sensors.values():
            if (
                len(distances) != 4
                or not all(
                    type(distance) in (int, float)
                    and math.isfinite(distance)
                    and distance >= 0
                    for distance in distances
                )
            ):
                raise ValueError('Proximity distances must be finite nonnegative meters')

        validate_snapshot(
            self.now,
            self.poses,
            {f'AMR_{index:02}' for index in range(1, self.count + 1)},
        )
        return (self.now, self.poses)

    def sensing(self, robot: str, command: tuple | list) -> float:
        """Combine ideal geometry with aligned native proximity distances.

        Args:
            robot: Robot ID present in the latest read snapshot.
            command: World [vx_mps, vy_mps, yaw_rate_radps]; XY selects sweep direction.

        Returns:
            Directional body clearance in meters, treating ideal geometry as sensor
            generation. Truth-derived sensing never corrects localization estimates.

        Raises:
            KeyError: If robot/sensor state is absent; read must run before sensing.
        """

        # Supplement native sensor blind spots without correcting localization.
        clearance_m = directional_clearance(
            self.poses[robot],
            command,
            self.c['radius_m'],
            self.world,
            [peer_pose for peer_id, peer_pose in self.poses.items() if peer_id != robot],
            self.obstacle,
        )
        robot_speed_mps = math.hypot(command[0], command[1])
        yaw_rad = self.poses[robot][2]

        if robot_speed_mps:
            for sensor_index, sensor_distance_m in enumerate(self.sensors[robot]):
                # Sensor_1..4 are spaced by pi/2 in the body frame; rotate them into world yaw.
                sensor_yaw_rad = yaw_rad + sensor_index * math.pi / 2

                # Fuse only native sensors aligned with the world travel direction.
                if (
                    (
                        (
                            command[0] * math.cos(sensor_yaw_rad)
                            + command[1] * math.sin(sensor_yaw_rad)
                        )
                        / robot_speed_mps
                    )
                    > PROXIMITY_ALIGNMENT_COSINE
                ):
                    clearance_m = min(clearance_m, sensor_distance_m)

        return clearance_m

    def step(self, commands: dict, status: dict, zones: dict, estimates: dict) -> None:
        """Apply commands then advance exactly one simulation step on the main thread.

        Args:
            commands: Robot ID to world [vx_mps, vy_mps, yaw_rate_radps].
            status: Robot ID to display label; does not determine ownership.
            zones: Zone ID to state/owner display record.
            estimates: Robot ID to selected [x_m, y_m] comparison marker position.

        Raises:
            ValueError: If any command vector is malformed or nonfinite.
            Exception: RPC failures propagate; successful apply alone does not imply
                a completed simulator step or completed task.
        """

        validate_commands(commands)

        # Publish the complete fleet command batch before advancing the shared simulator clock.
        self.sim.callScriptFunction('apply', self.bridge, commands, status, zones, estimates)
        self.sim.step()

    def set_obstacle(self, value: dict | None) -> None:
        """Place or hide the scenario obstacle through FleetBridge.obstacle.

        Args:
            value: World x/y/radius_m scenario record, or None to hide the object.

        This mutates sensor geometry and display; it does not acquire reservations.
        """

        self.obstacle = value
        self.sim.callScriptFunction('obstacle', self.bridge, value or {})

    def stop(self) -> None:
        """Stop owned stepping, restore viewport state, and close the RPC client.

        Raises:
            TimeoutError: If simulator does not stop before the wall-clock deadline.
            Exception: RPC errors propagate; socket/context close runs in finally.

        This does not terminate the simulator process; its launcher owns that process.
        """

        try:
            self.sim.stopSimulation()
            self.sim.setStepping(False)
            deadline = time.monotonic() + SIMULATION_STOP_TIMEOUT_S

            while self.sim.getSimulationState() != self.sim.simulation_stopped:
                if time.monotonic() > deadline:
                    raise TimeoutError('Simulator did not stop')

                time.sleep(SIMULATION_STOP_POLL_S)

            if hasattr(self, 'previous_display'):
                self.sim.setBoolParam(self.sim.boolparam_display_enabled, self.previous_display)
        finally:
            # Release the RPC connection even if simulator stop or viewport restoration fails.
            self.client.socket.close(linger=0)
            self.client.context.term()

    def manifest(self) -> dict:
        """Return simulator identity and sensor/motion metadata without stepping.

        Returns:
            Dictionary of backend/version/revision, saved scene SHA-256, engine
            identifiers, configured dt_s and explicit kinematic sensor model.

        Raises:
            OSError: If saved scene bytes cannot be read.
            Exception: Remote simulator metadata query failures propagate.
        """

        return {
            'backend': 'coppelia',
            'scene_sha256': hashlib.sha256(self.scene_path.read_bytes()).hexdigest(),
            'version': self.sim.getInt32Param(self.sim.intparam_program_version),
            'revision': self.sim.getInt32Param(self.sim.intparam_program_revision),
            'physics_engine': self.sim.getInt32Param(self.sim.intparam_dynamic_engine),
            'dynamics_engine_index_version': self.sim.getIntArrayProperty(self.sim.handle_scene, 'dynamicsEngine'),
            'local_safety_sensor_model': 'proximity+ideal_geometry',
            'motion': 'kinematic',
            'dt_s': self.c['dt_s'],
        }
