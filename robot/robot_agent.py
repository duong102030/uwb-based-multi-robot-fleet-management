"""Per-robot task lifecycle and atomic waypoint execution; no simulator API access."""

from fleet.robot_registry import RobotStatus
from planning.astar import astar
from robot.navigation import Navigation


class RobotAgent:
    """Own one active round-trip task and its navigation state.

    FleetManager applies messages and drives command on the simulation thread.
    request_id/token fence grants; services maps route indices to station stops.
    start_s, service_until, last_request and release_sent use simulation seconds.
    A COMPLETED agent still holds its bundle until fleet confirms RELEASE.
    """

    def __init__(self, robot, home, graph, config):
        """Initialize an idle robot at its configured parking node.

        Args:
            robot: Stable scene/API robot ID.
            home: Graph parking node ID.
            graph: World-XY routing graph, including station aliases.
            config: Effective robot configuration in SI units.
        """

        self.status = RobotStatus(robot, home)
        self.graph = graph
        self.config = config
        self.nav = Navigation(config)

        self.task = None
        self.route = []
        self.index = 0
        self.token = None

        self.request_id = None
        self.last_request = -1.0
        self.release_sent = -1.0

        self.service_until = None
        self.services = {}
        self.wait_s = 0.0
        self.start_s = 0.0

    @property
    def id(self):
        """Return the stable robot ID exposed by the public status record."""

        return self.status.robot_id

    def assign(self, task, now):
        """Build an outbound/service/home route and reset task-specific state.

        Args:
            task: Validated task dictionary containing id and stops.
            now: Assignment time in simulation seconds.

        Raises:
            ValueError: If A* cannot resolve or connect a stop/home.

        Assignment prepares the request; it does not grant motion ownership.
        """

        route = [self.status.home]
        services = {}

        for stop in task['stops']:
            route_part = astar(self.graph, route[-1], stop)
            route.extend(route_part[1:])
            services[len(route) - 1] = True

        # Reserve the return path as part of the atomic bundle, not only the outbound delivery.
        route.extend(astar(self.graph, route[-1], self.status.home)[1:])
        self.task = task
        self.route = route
        self.services = services
        self.index = 1
        self.token = None
        self.request_id = f'{self.id}:{task['id']}'
        self.status.task_id = task['id']
        self.status.state = 'REQUESTING'
        self.start_s = now
        self.wait_s = 0.0
        self.last_request = -1.0
        self.release_sent = -1.0
        self.service_until = None

    def grant(self, request, token):
        """Apply a grant only to the current request in a waiting state.

        Args:
            request: Task-scoped request ID echoed by the traffic manager.
            token: Acquired bundle generation token.

        Stale grants and grants after completion/fault are ignored.
        """

        # A delayed grant may refer to a finished task; it must not start the current one.
        if self.request_id != request or self.status.state not in ('REQUESTING', 'WAITING'):
            return

        self.token = token
        self.status.state = 'NAVIGATING'

    def command(self, pose, now, dt, service_s):
        """Track the next waypoint or hold for service and lifecycle conditions.

        Args:
            pose: Valid localization pose in world meters/radians.
            now: Current simulation time in seconds.
            dt: Control interval in simulation seconds.
            service_s: Station hold duration in simulation seconds.

        Returns:
            World (vx_mps, vy_mps, yaw_rate_radps). Completion here means the route
            ended; fleet still validates home clearance and reservation release.
        """

        if not self.task or self.status.state in ('WAITING', 'REQUESTING', 'COMPLETED', 'FAULT'):
            return self.nav.stop()

        if self.service_until is not None:
            if now < self.service_until:
                self.status.state = 'SERVICING'

                return self.nav.stop()

            self.service_until = None
            self.status.state = 'NAVIGATING'

        if self.index >= len(self.route):
            self.status.state = 'COMPLETED'

            return self.nav.stop()

        node = self.graph.nodes[self.route[self.index]]
        previous_node_id = self.route[self.index - 1]
        edge_speed_limit_mps = self.graph.adj[previous_node_id][node.id][1]
        world_velocity_command, has_arrived = self.nav.command(pose, (node.x, node.y), dt, edge_speed_limit_mps)

        if has_arrived:
            if self.index in self.services:
                self.service_until = now + service_s
                self.status.state = 'SERVICING'

            self.index += 1

        return world_velocity_command
