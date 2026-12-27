"""Central time reservations with a shared progress clock and payload-aware tracking.

All trajectories share phase time. A common slowdown preserves their planned spatial
ordering; faults latch the entire fleet. This is a simulation controller, not a
safety-rated industrial motion controller.
"""

from types import SimpleNamespace
import math

from fleet.fleet_manager import FleetManager
from planning.astar import astar
from planning.timed_trajectory import TimedReservations
from robot.adaptive_cruise import AdaptiveCruise
from robot.motion_profile import limits

# Existing observer blend and scheduling lead; preserve the original policy values.
MEASUREMENT_BLEND_GAIN = 0.2
PLANNING_LEAD_PHASE_S = 0.5


class ParallelFleet(FleetManager):
    """Own timed trajectory scheduling, shared phase and fault-latched motion.

    Inherits selected estimators/task queues from FleetManager, but uses timed
    reservations instead of atomic bundle release. phase/observation_phase are
    virtual seconds; now is simulation seconds. scale is dphase/dsimulation.
    Main-thread state includes pending planning generators, command velocities,
    ACC diagnostics and transport grant readiness; HTTP threads only enqueue.
    """

    def __init__(self, graph, world: dict, config: dict, scenario: dict, logger) -> None:
        """Initialize timed coordination using the validated fleet dependencies.

        Args:
            graph: World-XY routing graph.
            world: Warehouse geometry/configuration.
            config: Effective SI robot configuration, retained under public c.
            scenario: Validated timed scenario, retained under public s.
            logger: Simulation-time event sink.
        """

        super().__init__(graph, world, config, scenario, logger)

        homes = {
            r: (graph.nodes[a.status.home].x, graph.nodes[a.status.home].y)
            for (r, a) in self.agents.items()
        }
        self.reservations = TimedReservations(graph, homes, config)

        self.phase = 0.0
        self.observation_phase = 0.0
        self.scale = 0.0
        self.paused = False
        self.fault_reason = None

        self.velocities = {r: (0.0, 0.0) for r in self.agents}
        self.accelerations = {r: (0.0, 0.0) for r in self.agents}
        self.predicted = dict(homes)
        self.seen = {}

        self.ready = set()
        self.last_grant = {}

        self.cruise = {}
        self.planning_searches = {}

        self.motion = {r: limits(config) for r in self.agents}
        self.acc = AdaptiveCruise(config)

        self.last_heartbeat = {r: 0.0 for r in self.agents}
        self.task_ids = {t['id'] for t in scenario['tasks']}

        self.traffic = SimpleNamespace(table=SimpleNamespace(resources={}), max_wait=0.0)

    def submit(self, task: dict) -> dict:
        """Validate and enqueue a live round-trip task on the simulation thread.

        Args:
            task: Object with unique id, active robot, 1–12 station names in stops,
                and finite payload_kg within configured capacity.

        Returns:
            A sanitized queued task dictionary; this is not task completion.

        Raises:
            ValueError: For a latched fault, invalid/duplicate task, unreachable route,
                unknown robot/station or unsupported payload.
        """

        if self.fault_reason:
            raise ValueError('Fleet fault latched; restart the run after inspection')
        if not isinstance(task, dict):
            raise ValueError('Task must be an object')
        if task.get('robot') not in self.agents:
            raise ValueError('Unknown robot')
        if not isinstance(task.get('id'), str) or not 1 <= len(task['id']) <= 80:
            raise ValueError('Invalid task id')
        if task['id'] in self.task_ids:
            raise ValueError('Duplicate task id')

        stops = task.get('stops')

        if not isinstance(stops, list) or not 1 <= len(stops) <= 12:
            raise ValueError('Choose 1–12 stops')

        for stop in stops:
            if not isinstance(stop, str) or stop not in self.world['stations']:
                raise ValueError('Unknown station')

        previous = self.agents[task['robot']].status.home

        for stop in stops + [previous]:
            astar(self.graph, previous, stop)
            previous = self.graph.resolve(stop)

        payload = task.get('payload_kg', 0)

        if isinstance(payload, bool) or not isinstance(payload, (int, float)):
            raise ValueError('Invalid payload')

        limits(self.c, payload)

        clean = {'id': task['id'], 'robot': task['robot'], 'stops': list(stops), 'payload_kg': payload}

        self.task_ids.add(clean['id'])
        self.scheduler.queue.append(clean)
        self.s['tasks'].append(clean)
        self.log.event(self.now, 'TASK_SUBMITTED', clean['robot'], task=clean)
        return clean

    def set_paused(self, paused: bool) -> None:
        """Request shared-phase slowdown/resume without clearing a fault.

        Args:
            paused: Operating pause flag validated by the HTTP command boundary.

        Actual scale changes at ticks according to the existing slew bound.
        """

        self.paused = paused
        self.log.event(self.now, 'PAUSE_REQUEST' if paused else 'RESUME_REQUEST', None)

    def _fault(self, reason):
        """Latch a fleet-wide fault and retain reservation ownership."""

        if self.fault_reason:
            return

        self.fault_reason = reason

        for robot_id, agent in self.agents.items():
            agent.status.state = 'FAULT'
            agent.status.safety_stop = reason

        self.log.event(self.now, 'FLEET_FAULT', None, reason=reason)

    def _localize(self, truth, now, dt):
        """Predict world XY from commands and selected finite measurements.

        Args:
            truth: Validated world pose vectors used by sensor generation/explicit L0.
            now: Current simulation seconds.
            dt: Simulation control interval in seconds.

        May latch a localization fault. Evaluator truth never repairs an estimate.
        """

        self.poses = self.update_localization(truth, now)

        # Invalid data is display-only; fault braking never repairs pose from truth.
        if self.invalid_localization_ids:
            self._fault('INVALID_LOCALIZATION')

        for robot_id, pose in self.poses.items():
            previous_xy = self.predicted.get(robot_id)
            vx, vy = self.velocities[robot_id]
            predicted = (
                (previous_xy[0] + vx * dt, previous_xy[1] + vy * dt)
                if previous_xy
                else (pose.x, pose.y)
            )

            if pose.valid and self.seen.get(robot_id) != pose.measured_s:
                measurement_age_s = max(0.0, now - pose.measured_s)
                measured = (pose.x + vx * measurement_age_s, pose.y + vy * measurement_age_s)
                gain = 1.0 if pose.source == 'L0' or previous_xy is None else MEASUREMENT_BLEND_GAIN
                predicted = tuple((predicted[i] + gain * (measured[i] - predicted[i]) for i in range(2)))
                self.seen[robot_id] = pose.measured_s

            self.predicted[robot_id] = predicted

            if (
                (not pose.valid and now > self.c['localization_timeout_s'])
                or (pose.valid and now - pose.measured_s > self.c['localization_timeout_s'])
            ):
                self._fault('LOCALIZATION_STALE')

            if pose.valid and pose.uncertainty_m > self.c.get('max_parallel_uncertainty_m', 0.08):
                self._fault('LOCALIZATION_UNCERTAIN')

    def _messages(self):
        """Apply simulation-time heartbeats and token-matching trajectory grants."""

        for message in self.bus.receive(self.now):
            if message.robot_id not in self.agents:
                continue

            if message.type == 'HEARTBEAT':
                self.last_heartbeat[message.robot_id] = max(
                    self.last_heartbeat[message.robot_id],
                    message.timestamp_sim_s,
                )
            elif message.type == 'TRAJECTORY_GRANT':
                agent = self.agents[message.robot_id]

                if (
                    agent.task
                    and message.payload['task_id'] == agent.task['id']
                    and agent.token is not None
                    and message.payload['token'] == agent.token
                ):
                    self.ready.add(message.robot_id)

    def _assign(self):
        """Advance bounded candidate searches and commit only against a current plan set."""

        for robot_id, agent in self.agents.items():
            if agent.task is None:
                task = self.scheduler.take(robot_id)

                if task:
                    self.motion[robot_id] = limits(self.c, task.get('payload_kg', 0))
                    agent.assign(task, self.now)
                    agent.status.state = 'WAITING'
                    self.log.event(self.now, 'TASK_ASSIGN', robot_id, task=task, route=agent.route)

            if (
                not agent.task
                or (
                    robot_id in self.reservations.plans
                    and getattr(agent, 'planned_task', None) == agent.task['id']
                )
            ):
                continue

            planning_version = tuple(
                (rid, getattr(agent, 'planned_task', None))
                for rid, agent in self.agents.items()
            )

            if getattr(agent, 'failed_plan_version', None) == planning_version:
                continue

            search_state = self.planning_searches.get(robot_id)
            # A suspended search may outlive its requested departure; restart instead of committing
            # an expired reference.
            requested_start_s = self.phase + PLANNING_LEAD_PHASE_S

            if (
                search_state is None
                or search_state['version'] != planning_version
                or search_state['start'] < self.phase
            ):
                search_state = {
                    'version': planning_version,
                    'start': requested_start_s,
                    'search': self.reservations.search(
                        robot_id,
                        agent.route,
                        requested_start_s,
                        self.motion[robot_id],
                        agent.services,
                        self.s['service_s'],
                        self.s.get('edge_speed_mps'),
                    ),
                }
                self.planning_searches[robot_id] = search_state

            trajectory = None

            try:
                for _ in range(self.c.get('planning_candidates_per_tick', 4)):
                    try:
                        next(search_state['search'])
                    except StopIteration as completed:
                        trajectory = completed.value
                        break
            except ValueError as error:
                self.planning_searches.pop(robot_id, None)
                agent.failed_plan_version = planning_version
                agent.status.safety_stop = 'PLANNING_WAIT'

                if getattr(agent, 'planning_error', None) != str(error):
                    self.log.event(self.now, 'PLANNING_WAIT', robot_id, reason=str(error))
                    agent.planning_error = str(error)

                continue

            if trajectory is None:
                agent.status.safety_stop = 'PLANNING'
                continue

            self.planning_searches.pop(robot_id, None)
            # A completed search is committed here, on the sole simulation thread.
            self.reservations.commit(robot_id, trajectory, search_state['start'])
            agent.planned_task = agent.task['id']
            agent.status.safety_stop = None
            agent.token = f'{robot_id}:{agent.task['id']}'
            self.ready.discard(robot_id)
            self.log.event(
                self.now,
                'TIMED_GRANT',
                robot_id,
                token=agent.token,
                start_phase_s=trajectory.start,
                end_phase_s=trajectory.end,
                segments=[
                    {
                        'from': s.source,
                        'to': s.target,
                        'start': s.start,
                        'end': s.end,
                        'service': s.service,
                    }
                    for s in trajectory.segments
                ],
            )

        self.traffic.max_wait = self.reservations.max_wait

    def _track(self, robot_id, target, dt):
        """Limit world-XY command change using payload-aware motion bounds.

        Args:
            robot_id: Active robot ID.
            target: Desired world (x_m, y_m) at the next control step.
            dt: Simulation control interval in seconds.

        Returns:
            World (vx_mps, vy_mps, yaw_rate_radps), with yaw rate zero. Updates owned
            velocity and acceleration records; braking/acceleration remain kinematic.
        """

        previous_velocity = self.velocities[robot_id]
        estimated_xy = self.predicted[robot_id]
        profile = self.motion[robot_id]
        desired = tuple(((target[i] - estimated_xy[i]) / dt for i in range(2)))
        magnitude = math.hypot(*desired)

        if magnitude > profile['speed']:
            desired = tuple((x * profile['speed'] / magnitude for x in desired))

        velocity_delta = tuple((desired[i] - previous_velocity[i] for i in range(2)))
        delta_speed = math.hypot(*velocity_delta)
        decelerating = sum((previous_velocity[i] * velocity_delta[i] for i in range(2))) < 0
        velocity_bound = (profile['brake'] if decelerating else profile['acceleration']) * dt
        factor = min(1.0, velocity_bound / max(delta_speed, 1e-12))
        result = tuple((previous_velocity[i] + factor * velocity_delta[i] for i in range(2)))
        self.accelerations[robot_id] = tuple(((result[i] - previous_velocity[i]) / dt for i in range(2)))
        self.velocities[robot_id] = result

        return (*result, 0.0)

    def tick(self, adapter, truth: dict, now: float) -> tuple:
        """Compute a timed tick with a shared phase clock; do not step simulation.

        Args:
            adapter: Local sensing/obstacle interface.
            truth: Adapter world [x_m, y_m, yaw_rad] sensor/evaluator input.
            now: Simulation timestamp in seconds, independent of phase progress.

        Returns:
            (commands, display_status, zone_records, estimate_markers). Commands use
            world m/s and rad/s; markers use world meters. Faults latch ownership
            and apply command braking; Resume cannot clear a latched fault.
        """

        dt = self.c['dt_s']
        self.now = now
        # Evaluation uses the pre-tick reference matching the poses read before this command batch.
        self.observation_phase = self.phase
        self._localize(truth, now, dt)
        spec = self.s.get('heartbeat_fault')

        if spec and (not self.fault_injected):
            pose_xy = self.predicted[spec['robot']]
            zone_id = self.world['zones'][spec['when_in_zone']]

            if abs(pose_xy[0] - zone_id['x']) < 0.6 and abs(pose_xy[1] - zone_id['y']) < 0.6:
                self.fault_injected = True

        for robot_id in self.agents:
            if not (spec and self.fault_injected and (robot_id == spec['robot'])):
                self.bus.send('HEARTBEAT', robot_id, now)

        self._messages()

        if (
            now > self.c['heartbeat_timeout_s']
            and any((now - t > self.c['heartbeat_timeout_s'] for t in self.last_heartbeat.values()))
        ):
            self._fault('HEARTBEAT_TIMEOUT')

        if not self.fault_reason:
            self._assign()

        # Slow the common phase while grants, sensing or planning prevent progress.
        desired_scale = (
            0.0
            if (
                self.paused
                or self.fault_reason
                or self.planning_searches
                or any((not pose_xy.valid for pose_xy in self.poses.values()))
            )
            else 1.0
        )

        for robot_id, agent in self.agents.items():
            plan = self.reservations.plans.get(robot_id)

            if not plan or not agent.task or agent.token is None:
                continue

            if now - self.last_grant.get(robot_id, -1) > 0.2:
                self.bus.send(
                    'TRAJECTORY_GRANT',
                    robot_id,
                    now,
                    task_id=agent.task['id'],
                    token=agent.token,
                )
                self.last_grant[robot_id] = now

            if (
                robot_id not in self.ready
                and (
                    self.phase + self.scale ** 2 / (2 * self.c.get('phase_slew_per_s', 0.15)) + dt
                    >= plan.start
                )
            ):
                desired_scale = 0.0

            if self.phase < plan.start:
                continue

            future = plan.at(self.phase + dt)
            point = plan.at(self.phase)
            direction = ((future[0] - point[0]) / dt, (future[1] - point[1]) / dt)
            pose_xy = self.predicted[robot_id]

            if math.dist(pose_xy, point) > self.c.get('tracking_envelope_m', 0.12):
                self._fault('TRACKING_ENVELOPE')
                desired_scale = 0.0

            sensing = direction if math.hypot(*direction) > 1e-05 else self.velocities[robot_id]
            local_gap = adapter.sensing(robot_id, (*sensing, 0.0))
            cruise_limits = {**self.motion[robot_id], 'brake': self.c.get('coordination_deceleration_mps2', 0.12)}
            self.cruise[robot_id] = self.acc.evaluate(
                robot_id,
                direction,
                self.poses,
                self.velocities,
                cruise_limits,
                now,
                local_gap,
            )
            reference_speed_mps = math.hypot(*direction)

            if reference_speed_mps > 1e-05:
                desired_scale = min(desired_scale, self.cruise[robot_id]['speed_limit_mps'] / reference_speed_mps)

        desired_scale = max(0.0, min(1.0, desired_scale))
        slew = self.c.get('phase_slew_per_s', 0.15) * dt
        # A common scale preserves the relative schedule; this is not independent ACC.
        self.scale += max(-slew, min(slew, desired_scale - self.scale))

        if self.fault_reason:
            self.scale = 0.0

        next_phase = self.phase + self.scale * dt
        commands = {}
        zones = {}

        for robot_id, agent in self.agents.items():
            plan = self.reservations.plans.get(robot_id)
            previous_velocity = self.velocities[robot_id]

            if self.fault_reason:
                robot_speed_mps = math.hypot(*previous_velocity)
                # A latched fault ramps commands down with the payload profile while retaining
                # reservations.
                speed_drop_mps = self.motion[robot_id]['emergency_brake'] * dt
                self.velocities[robot_id] = tuple(
                    x * max(0.0, 1 - speed_drop_mps / max(robot_speed_mps, 1e-12))
                    for x in previous_velocity
                )
                commands[robot_id] = (*self.velocities[robot_id], 0.0)
                continue

            if not plan or not agent.task or robot_id not in self.ready or (next_phase < plan.start):
                commands[robot_id] = self._track(robot_id, self.predicted[robot_id], dt)
                agent.wait_s += dt if agent.task else 0
                continue

            target = plan.at(next_phase)
            current = plan.at(self.phase)
            predicted = self.predicted[robot_id]
            gain = self.c.get('tracking_gain', 0.8)
            tracking_target = tuple(
                predicted[i] + (target[i] - current[i]) + gain * (current[i] - predicted[i]) * dt
                for i in range(2)
            )
            commands[robot_id] = self._track(robot_id, tracking_target, dt)
            segment = plan.segment(self.phase)
            agent.status.state = 'SERVICING' if segment and segment.service else 'NAVIGATING'
            agent.status.safety_stop = 'PAUSED' if self.paused else 'ACC_LIMIT' if desired_scale < 0.99 else None

            if (
                self.phase >= plan.end
                and math.dist(predicted, plan.home) < self.c['arrival_tolerance_m']
                and math.hypot(*self.velocities[robot_id]) < 0.03
            ):
                self.finish(agent)
                agent.status.safety_stop = None
                agent.planned_task = None
                # A robot without a plan occupies its home in TimedReservations.
                del self.reservations.plans[robot_id]
                self.ready.discard(robot_id)
                self.cruise.pop(robot_id, None)

            for zone_id, zone_config in self.world['zones'].items():
                if (
                    (
                        abs(predicted[0] - zone_config['x'])
                        < zone_config['half_size'] + self.c['radius_m']
                    )
                    and (
                        abs(predicted[1] - zone_config['y'])
                        < zone_config['half_size'] + self.c['radius_m']
                    )
                ):
                    entry = zones.setdefault(zone_id, {'owner': robot_id, 'state': 'OCCUPIED'})

                    if robot_id not in entry['owner']:
                        entry['owner'] += ', ' + robot_id

        self.phase = next_phase

        if self.fault_reason:
            self.traffic.table.resources = {'fleet': SimpleNamespace(owner='fleet', state='BLOCKED')}
            zones = {zone_id: {'owner': 'fleet', 'state': 'BLOCKED'} for zone_id in self.world['zones']}

        status = {
            robot_id: f'{agent.status.state} | {agent.status.safety_stop or '-'} | {agent.status.task_id or '-'}'
            for (robot_id, agent) in self.agents.items()
        }

        return (
            commands,
            status,
            zones,
            {robot_id: [pose_xy.x, pose_xy.y] for robot_id, pose_xy in self.poses.items()},
        )

    def reservation_valid(self, robot: str, truth: tuple | list) -> bool:
        """Independently evaluate actual tracking at the pre-tick phase.

        Args:
            robot: Active robot ID.
            truth: Actual world [x_m, y_m, yaw_rad] for evaluation only.

        Returns:
            Whether actual XY lies within the configured tracking envelope. This
            result is a metric; it must not correct the navigation estimate.
        """

        plan = self.reservations.plans.get(robot)
        expected = plan.at(self.observation_phase) if plan else self.reservations.homes[robot]

        return math.dist(truth[:2], expected) <= self.c.get('tracking_envelope_m', 0.12)
