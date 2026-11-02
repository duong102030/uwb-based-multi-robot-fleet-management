"""Atomic FIFO bundle arbitration and simulation-time heartbeat fault retention."""

from fleet.reservation_table import ReservationTable
from planning.conflict_detector import wait_cycles


class TrafficManager:
    """Own pending/active requests and the atomic reservation table.

    Only the simulation thread mutates this state. pending entries are
    (request_id, resource_set, requested_sim_s); active entries are
    (request_id, token). emit records/sends protocol events through FleetManager.
    Blocked ownership remains until the run is explicitly restarted.
    """

    def __init__(self, emit, timeout=0.7):
        """Initialize atomic ownership and request bookkeeping.

        Args:
            emit: Callback (kind, robot_id, **payload) for protocol events.
            timeout: Heartbeat timeout in simulation seconds; fleet passes config value.
        """

        self.table = ReservationTable()
        self.pending = {}
        self.active = {}
        self.finished = set()
        self.last_heartbeat = {}
        self.emit = emit
        self.timeout = timeout
        self.max_wait = 0
        self.disabled = set()
        self.wait_notified = set()

    def request(self, robot, request, resources, now):
        """Record a new bundle request or replay its matching active grant.

        Args:
            robot: Requesting robot ID.
            request: Task-scoped request ID; finished requests cannot reactivate ownership.
            resources: Canonical resource IDs for the entire round trip.
            now: Request receipt time in simulation seconds.

        A different request cannot replace an active bundle. Duplicates retain the
        original pending timestamp so retries do not lose FIFO priority.
        """

        if request in self.finished:
            return

        if robot in self.active:
            active_request_id, token = self.active[robot]

            if active_request_id == request:
                self.emit('RESERVE_GRANT', robot, request_id=active_request_id, token=token)

            return

        if robot not in self.pending:
            self.pending[robot] = (request, frozenset(resources), now)
            self.emit('RESERVE_REQUEST', robot, request_id=request, resources=sorted(resources))

    def update(self, now):
        """Block timed-out owners and grant eligible pending bundles.

        Args:
            now: Current simulation time in seconds.

        FIFO is ordered by original receipt time then robot ID. An older request
        reserves priority on intersecting resources even while it cannot acquire;
        independent bundles may still proceed. Cycle detection only emits diagnostics.
        """

        for robot in list(self.active):
            if now - self.last_heartbeat.get(robot, now) > self.timeout:
                if any(
                    reservation.owner == robot and reservation.state != 'BLOCKED'
                    for reservation in self.table.resources.values()
                ):
                    self.table.block(robot)
                    self.emit('HEARTBEAT_TIMEOUT', robot)

        # Older intersecting requests keep priority even while waiting; disjoint bundles may still
        # proceed.
        earlier_resources = set()

        for robot, (request_id, resources, requested_sim_s) in sorted(list(self.pending.items()), key=lambda p: (p[1][2], p[0])):
            self.max_wait = max(self.max_wait, now - requested_sim_s)

            if resources & (earlier_resources | self.disabled):
                self.notify_wait(
                    robot,
                    request_id,
                    'CLOSED_EXIT' if resources & self.disabled else 'OLDER_REQUEST',
                )
                earlier_resources.update(resources)
                continue

            token = self.table.acquire(robot, resources)

            if token:
                self.active[robot] = (request_id, token)
                del self.pending[robot]
                self.last_heartbeat[robot] = now
                self.emit('RESERVE_GRANT', robot, request_id=request_id, token=token)
            else:
                self.notify_wait(robot, request_id, 'RESOURCE_BUSY')
                earlier_resources.update(resources)

        wait_for = {
            r: {self.table.resources[x].owner for x in resources if x in self.table.resources}
            for (r, (_, resources, _)) in self.pending.items()
        }

        for cycle in wait_cycles(wait_for):
            self.emit('DEADLOCK', None, cycle=cycle)

    def notify_wait(self, robot, request, reason):
        """Emit one WAIT notification per request without modifying ownership.

        Args:
            robot: Requesting robot ID.
            request: Task-scoped request ID used for duplicate suppression.
            reason: Existing protocol reason string.
        """

        if request not in self.wait_notified:
            self.wait_notified.add(request)
            self.emit('RESERVE_WAIT', robot, request_id=request, reason=reason)

    def release(self, robot, token, clear):
        """Release a fenced bundle and mark its request finished.

        Args:
            robot: Owner robot ID.
            token: Current reservation generation token.
            clear: Fleet-confirmed body/home clearance using selected localization.

        Returns:
            True only when the table releases matching, unblocked ownership.
        """

        if self.table.release(robot, token, clear):
            request_id, _ = self.active.pop(robot)
            self.finished.add(request_id)
            self.emit('RELEASE', robot, token=token)
            return True

        return False
