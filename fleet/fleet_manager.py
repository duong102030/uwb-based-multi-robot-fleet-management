"""Atomic route-bundle coordination; simulation-thread-owned fleet state."""

from dataclasses import asdict
import math

from communication.transport import Transport
from fleet.task_scheduler import TaskScheduler
from fleet.traffic_manager import TrafficManager
from localization.ground_truth import GroundTruth
from localization.uwb_simulator import UWBSimulator
from localization.validation import is_finite_pose, invalid_pose_snapshot
from robot.robot_agent import RobotAgent
from robot.safety_controller import SafetyController


class FleetManager:
    """Own atomic coordination state and per-robot estimators on the main thread.

    c/s retain effective robot/scenario config under established public names.
    agents own active tasks, scheduler owns pending tasks and traffic owns atomic
    bundles. poses contains selected localization estimates; truth is only sensor
    input, explicit L0 feedback, fault injection or independent evaluation.
    """

    def __init__(self, graph, world: dict, config: dict, scenario: dict, logger) -> None:
        """Initialize scheduler, transport, atomic traffic and localization.

        Args:
            graph: World-XY routing graph.
            world: Warehouse geometry/configuration.
            config: Effective SI robot configuration, retained as c.
            scenario: Validated scenario configuration, retained as s.
            logger: Event sink exposing event(simulation_s, kind, robot_id, **payload).
        """

        self.graph = graph
        self.world = world
        self.c = config
        self.s = scenario
        self.log = logger
        self.now = 0.0

        self.bus = Transport(scenario['transport'], scenario['seed'])
        self.traffic = TrafficManager(self.emit, config['heartbeat_timeout_s'])
        self.scheduler = TaskScheduler(scenario['tasks'])

        self.agents = {}
        self.localization = {}
        self.poses = {}

        self.completed = []

        self.fault_injected = False
        self.fault_since = {}
        self.entered = set()
        self.last_hb = {}

        self.safety = SafetyController(config)

        for i in range(1, scenario['robots'] + 1):
            robot_id = f'AMR_{i:02}'
            self.agents[robot_id] = RobotAgent(robot_id, f'Home_{i:02}', graph, config)
            localization_config = scenario['localization']
            self.localization[robot_id] = (
                GroundTruth()
                if localization_config['mode'] == 'L0'
                else UWBSimulator(
                    localization_config,
                    world['anchors'],
                    config['tag_height_m'],
                    scenario['seed'] + i,
                )
            )

    def update_localization(self, truth: dict, now_s: float) -> dict:
        """Validate estimates and retain finite invalid snapshots for fault display.

        Args:
            truth: Adapter world [x_m, y_m, yaw_rad] vectors used to generate sensors.
            now_s: Current simulation timestamp in seconds.

        Returns:
            Robot ID to Pose mapping; invalid snapshots stay invalid. Updates
            invalid_localization_ids and never repairs noisy estimates from truth.
        """

        poses = {}
        self.invalid_localization_ids = set()

        for robot_id, truth_pose in truth.items():
            pose = self.localization[robot_id].update(truth_pose, now_s)

            if not is_finite_pose(pose, now_s):
                home = self.graph.nodes[self.agents[robot_id].status.home]
                pose = invalid_pose_snapshot(self.poses.get(robot_id), (home.x, home.y), now_s)
                self.invalid_localization_ids.add(robot_id)

            poses[robot_id] = pose

        return poses

    def emit(self, kind, robot, **payload):
        """Record an event and enqueue applicable atomic protocol replies.

        Args:
            kind: Existing event name; heartbeat timeout also faults its agent.
            robot: Robot ID, or None for fleet-level events.
            **payload: Protocol/event fields; forwarded unchanged.

        All timestamps are simulation seconds from self.now.
        """

        self.log.event(self.now, kind, robot, **payload)

        if kind in ('RESERVE_GRANT', 'RESERVE_WAIT'):
            self.bus.send(kind, robot, self.now, **payload)

        if kind == 'HEARTBEAT_TIMEOUT':
            agent = self.agents[robot]
            agent.status.state = 'FAULT'
            agent.status.safety_stop = 'HEARTBEAT_TIMEOUT'
            agent.nav.stop()

    def clear_to_release(self, agent):
        """Check a fresh selected pose at home and outside all shared node bodies.

        Args:
            agent: RobotAgent whose current bundle may be released.

        Returns:
            True only if validity, age, home tolerance and uncertainty-inflated body
            clearance checks pass. Does not release resources itself.
        """

        robot_pose = self.poses[agent.id]
        home_node = self.graph.nodes[agent.status.home]

        if not robot_pose.valid or self.now - robot_pose.measured_s > self.c['localization_timeout_s']:
            return False
        if (
            math.hypot(robot_pose.x - home_node.x, robot_pose.y - home_node.y)
            > self.c['arrival_tolerance_m'] + robot_pose.uncertainty_m
        ):
            return False

        clearance_margin_m = self.c['radius_m'] + self.c['safety_margin_m'] + robot_pose.uncertainty_m

        return all(
            math.hypot(robot_pose.x - node.x, robot_pose.y - node.y) > clearance_margin_m
            for node in self.graph.nodes.values()
            if node.type != 'parking'
        )

    def handle_messages(self):
        """Apply token-fenced atomic protocol messages on the simulation thread."""

        for message in self.bus.receive(self.now):
            agent = self.agents.get(message.robot_id)

            if not agent:
                continue

            message_payload = message.payload

            if message.type == 'HEARTBEAT':
                if message.timestamp_sim_s > self.traffic.last_heartbeat.get(agent.id, -1):
                    self.traffic.last_heartbeat[agent.id] = message.timestamp_sim_s
                    agent.status.heartbeat_s = message.timestamp_sim_s
            elif message.type == 'RESERVE_REQUEST':
                self.traffic.request(
                    agent.id,
                    message_payload['request_id'],
                    message_payload['resources'],
                    self.now,
                )
            elif message.type == 'RESERVE_GRANT':
                agent.grant(message_payload['request_id'], message_payload['token'])
            elif message.type == 'RESERVE_WAIT':
                if (
                    agent.task
                    and agent.request_id == message_payload['request_id']
                    and agent.status.state in ('REQUESTING', 'WAITING')
                ):
                    agent.status.state = 'WAITING'
            elif message.type == 'RELEASE':
                if self.traffic.release(
                    agent.id,
                    message_payload['token'],
                    agent.status.state == 'COMPLETED' and self.clear_to_release(agent),
                ):
                    self.finish(agent)

    def finish(self, a):
        """Record task completion after the mode-specific return/release checks.

        Args:
            a: Agent whose task has met its mode's completion contract.

        Appends simulation-time task metrics and clears active task/token state.
        Atomic callers release first; timed callers use their trajectory/home checks.
        """

        item = {
            'task_id': a.task['id'],
            'robot_id': a.id,
            'assigned_s': a.start_s,
            'completed_s': self.now,
            'duration_s': self.now - a.start_s,
            'waiting_s': a.wait_s,
        }
        self.completed.append(item)
        self.log.event(self.now, 'TASK_COMPLETED', a.id, **item)
        a.task = None
        a.token = None
        a.status.task_id = None
        a.status.state = 'IDLE'

    def tick(self, adapter, truth: dict, now: float) -> tuple:
        """Compute one atomic control tick without stepping the simulator.

        Args:
            adapter: Sensor/obstacle interface; sensing generates local clearance.
            truth: Validated world pose vectors for sensor generation/fault injection.
            now: Current simulation time in seconds.

        Returns:
            (commands, display_status, zone_records, estimate_markers). Commands are
            world [vx_mps, vy_mps, yaw_rate_radps]; markers are world [x_m, y_m].
            Faults retain atomic ownership; only main.py applies/steps the result.
        """

        self.now = now
        dt_s = self.c['dt_s']
        self.poses = self.update_localization(truth, now)

        for robot_id in self.invalid_localization_ids:
            agent = self.agents[robot_id]
            agent.status.state = 'FAULT'
            agent.status.safety_stop = 'INVALID_LOCALIZATION'
            agent.nav.stop()
            self.traffic.table.block(robot_id)

        heartbeat_fault = self.s.get('heartbeat_fault')

        if heartbeat_fault and (not self.fault_injected):
            robot_id = heartbeat_fault['robot']
            # Truth only locates the scenario's synthetic heartbeat-loss trigger.
            robot_pose = truth[robot_id]
            fault_zone = self.world['zones'][heartbeat_fault['when_in_zone']]

            if (
                abs(robot_pose[0] - fault_zone['x']) < 0.6
                and abs(robot_pose[1] - fault_zone['y']) < 0.6
            ):
                self.fault_injected = True
                self.log.event(now, 'INJECT_HEARTBEAT_LOSS', robot_id)

        for robot_id, agent in self.agents.items():
            if (
                not (heartbeat_fault and self.fault_injected and (robot_id == heartbeat_fault['robot']))
                and now - self.last_hb.get(robot_id, -1) >= 0.1 - 1e-08
            ):
                self.bus.send('HEARTBEAT', robot_id, now)
                self.last_hb[robot_id] = now

            if agent.task is None and agent.status.state == 'IDLE':
                task = self.scheduler.take(robot_id)

                if task:
                    agent.assign(task, now)
                    self.log.event(now, 'TASK_ASSIGN', robot_id, task=task, route=agent.route)

            if agent.task and agent.status.state in ('REQUESTING', 'WAITING'):
                agent.wait_s += dt_s
                agent.status.state = 'WAITING'

                if now - agent.last_request >= 0.2 - 1e-08:
                    self.bus.send(
                        'RESERVE_REQUEST',
                        robot_id,
                        now,
                        request_id=agent.request_id,
                        resources=sorted(self.graph.resources(agent.route)),
                    )
                    agent.last_request = now

        # Announced obstacles close edges before pending bundles are arbitrated.
        self.traffic.disabled = set()

        if adapter.obstacle:
            obstacle = adapter.obstacle

            for edge in self.world['edges']:
                source_node, target_node = [self.graph.nodes[edge[k]] for k in ('from', 'to')]
                edge_dx_m, edge_dy_m = (target_node.x - source_node.x, target_node.y - source_node.y)
                projection_fraction = max(
                    0,
                    min(
                        1,
                        (
                            (
                                (obstacle['x'] - source_node.x) * edge_dx_m
                                + (obstacle['y'] - source_node.y) * edge_dy_m
                            )
                            / (edge_dx_m * edge_dx_m + edge_dy_m * edge_dy_m)
                        ),
                    ),
                )

                if (
                    math.hypot(
                        obstacle['x'] - (source_node.x + projection_fraction * edge_dx_m),
                        obstacle['y'] - (source_node.y + projection_fraction * edge_dy_m),
                    )
                    < self.c['radius_m'] + obstacle['radius_m'] + self.c['safety_margin_m']
                ):
                    self.traffic.disabled.add('edge:' + ':'.join(sorted((edge['from'], edge['to']))))

        # Process requests before arbitration, then consume its replies in the same tick.
        self.handle_messages()
        self.traffic.update(now)
        self.handle_messages()

        commands = {}

        for robot_id, agent in self.agents.items():
            robot_pose = self.poses[robot_id]

            if agent.status.state == 'COMPLETED':
                if now - agent.release_sent >= 0.2 - 1e-08:
                    self.bus.send('RELEASE', robot_id, now, token=agent.token)
                    agent.release_sent = now

                commands[robot_id] = agent.nav.stop()
                continue

            if not agent.task or agent.status.state in ('WAITING', 'REQUESTING', 'FAULT'):
                commands[robot_id] = agent.nav.stop()
                continue

            if not robot_pose.valid or now - robot_pose.measured_s > self.c['localization_timeout_s']:
                world_velocity_command = agent.nav.stop()
                reason = 'LOCALIZATION_STALE'
            else:
                world_velocity_command = agent.command(robot_pose, now, dt_s, self.s['service_s'])
                reason = self.safety.check(
                    robot_pose,
                    now,
                    world_velocity_command,
                    adapter.sensing(robot_id, world_velocity_command),
                    self.traffic.table.valid(robot_id, agent.token),
                )

            if reason != agent.status.safety_stop:
                self.log.event(
                    now,
                    'SAFETY_STOP' if reason else 'SAFETY_RESUME',
                    robot_id,
                    reason=reason,
                )
                agent.status.safety_stop = reason

            if reason:
                commands[robot_id] = agent.nav.stop()

                if reason == 'LOCALIZATION_STALE':
                    self.fault_since.setdefault(robot_id, now)

                    if now - self.fault_since[robot_id] > self.c['localization_timeout_s']:
                        agent.status.state = 'FAULT'
                        self.traffic.table.block(robot_id)
                        self.log.event(now, 'FAULT_REPORT', robot_id, reason=reason)
            else:
                self.fault_since.pop(robot_id, None)
                commands[robot_id] = world_velocity_command

            if agent.token and robot_pose.valid:
                for zone_id, v in self.world['zones'].items():
                    margin = self.c['radius_m'] + robot_pose.uncertainty_m
                    inside = (
                        abs(robot_pose.x - v['x']) < v['half_size'] + margin
                        and abs(robot_pose.y - v['y']) < v['half_size'] + margin
                    )
                    key = (robot_id, zone_id, agent.token)

                    if inside and key not in self.entered:
                        if self.traffic.table.enter(robot_id, agent.token, 'zone:' + zone_id):
                            self.entered.add(key)
                            self.log.event(now, 'ENTER', robot_id, resource='zone:' + zone_id, token=agent.token)

                    if not inside and key in self.entered:
                        self.entered.remove(key)
                        reservation = self.traffic.table.resources.get('zone:' + zone_id)

                        if (
                            reservation
                            and reservation.owner == robot_id
                            and reservation.token == agent.token
                            and reservation.state == 'OCCUPIED'
                        ):
                            reservation.state = 'RESERVED'
                            self.log.event(now, 'EXIT', robot_id, resource='zone:' + zone_id, token=agent.token)

                    if inside and (not agent.status.safety_stop) and (agent.status.state == 'NAVIGATING'):
                        agent.status.state = 'CROSSING'
                    elif not inside and agent.status.state == 'CROSSING':
                        agent.status.state = 'NAVIGATING'

        zones = {
            zone_id: asdict(v)
            for zone_id in self.world['zones']
            if (v := self.traffic.table.resources.get('zone:' + zone_id))
        }
        status = {
            robot_id: (
                f'{agent.status.state} | {agent.status.safety_stop or '-'} | '
                f'{agent.status.task_id or '-'} | '
                f'wp {(agent.route[agent.index] if agent.task and agent.index < len(agent.route) else '-')}'
            )
            for (robot_id, agent) in self.agents.items()
        }

        return (
            commands,
            status,
            zones,
            {robot_id: [robot_pose.x, robot_pose.y] for robot_id, robot_pose in self.poses.items()},
        )

    @property
    def done(self) -> bool:
        """Return whether both the queue and active tasks are empty."""

        return not self.scheduler.queue and all((a.task is None for a in self.agents.values()))
