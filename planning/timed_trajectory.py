"""Prioritized continuous swept-disc reservations on a shared virtual clock."""

from dataclasses import dataclass
import math

import numpy as np

# Analytic maxima of the quintic progress derivatives on normalized u in [0, 1].
QUINTIC_PEAK_SPEED_FACTOR = 1.875
QUINTIC_PEAK_ACCELERATION_FACTOR = 10 / math.sqrt(3)
QUINTIC_PEAK_JERK_FACTOR = 60
# Existing reserved acceleration/jerk headroom for closed-loop tracking.
PROFILE_LIMIT_FRACTION = 0.5


@dataclass
class Segment:
    """Represent one rest-to-rest motion or service interval on the phase clock.

    start/end are phase seconds; a/b are world-XY meter tuples. source/target
    are graph node IDs. service identifies a stationary station-hold segment.
    """

    start: float
    end: float
    a: tuple
    b: tuple
    source: str
    target: str
    service: bool = False

    def point(self, t):
        """Evaluate clamped quintic progress on this phase interval.

        Args:
            t: Phase time in seconds; not simulation or wall-clock time.

        Returns:
            World (x_m, y_m). Valid constructed segments have positive duration.
        """

        u = max(0.0, min(1.0, (t - self.start) / (self.end - self.start)))
        s = 10 * u ** 3 - 15 * u ** 4 + 6 * u ** 5

        return tuple((x + (y - x) * s for x, y in zip(self.a, self.b)))


class Trajectory:
    """Own a round-trip quintic reference and stationary service segments.

    start/end use phase seconds; home is world XY in meters. Before departure
    and after completion, at/samples return home. This class does not execute
    motion or access localization/simulator state.
    """

    def __init__(self, route, graph, start, limits, service_indices, service_s, speed_limit):
        """Build a trajectory from graph edges and payload-aware kinematic limits.

        Args:
            route: Ordered round-trip node IDs including return home.
            graph: World-XY graph; edge lengths are meters.
            start: Departure phase time in seconds.
            limits: speed (m/s), acceleration (m/s²), jerk (m/s³) profile values.
            service_indices: Route target indices requiring a hold.
            service_s: Hold duration in phase seconds.
            speed_limit: Optional scenario speed override in m/s; otherwise edge limit.

        Each edge duration satisfies the quintic speed, acceleration and jerk bounds.
        """

        self.start = start
        self.home = (graph.nodes[route[0]].x, graph.nodes[route[0]].y)
        self.segments = []
        at = start

        for index, (a, b) in enumerate(zip(route, route[1:]), 1):
            na, nb = (graph.nodes[a], graph.nodes[b])
            pa, pb = ((na.x, na.y), (nb.x, nb.y))
            distance = math.dist(pa, pb)
            v = min(limits['speed'], speed_limit if speed_limit is not None else graph.adj[a][b][1])
            # Choose the slowest derivative bound so the same quintic respects speed, acceleration
            # and jerk.
            duration = max(
                QUINTIC_PEAK_SPEED_FACTOR * distance / v,
                math.sqrt(
                    (
                        QUINTIC_PEAK_ACCELERATION_FACTOR * distance
                        / (PROFILE_LIMIT_FRACTION * limits['acceleration'])
                    ),
                ),
                (
                    (QUINTIC_PEAK_JERK_FACTOR * distance / (PROFILE_LIMIT_FRACTION * limits['jerk']))
                    ** (1 / 3)
                ),
            )
            self.segments.append(Segment(at, at + duration, pa, pb, a, b))
            at += duration

            if index in service_indices and service_s:
                self.segments.append(Segment(at, at + service_s, pb, pb, b, b, True))
                at += service_s

        self.end = at

    def at(self, t):
        """Return world XY meters at phase time t, holding home outside the trip."""

        if t <= self.start:
            return self.home

        for s in self.segments:
            if t <= s.end:
                return s.point(t)

        return self.home

    def segment(self, t):
        """Return the segment containing phase seconds t, or None outside intervals."""

        return next((s for s in self.segments if s.start <= t < s.end), None)

    def samples(self, times):
        """Evaluate multiple phase timestamps as an N-by-2 world meter array.

        Args:
            times: NumPy vector of N phase timestamps in seconds.

        Returns:
            NumPy array shaped (N, 2), ordered [world_x_m, world_y_m].
        """

        points = np.tile(self.home, (len(times), 1)).astype(float)

        for s in self.segments:
            mask = (times >= s.start) & (times <= s.end)
            u = np.clip((times[mask] - s.start) / (s.end - s.start), 0, 1)
            f = 10 * u ** 3 - 15 * u ** 4 + 6 * u ** 5
            points[mask] = np.asarray(s.a) + f[:, None] * (np.asarray(s.b) - s.a)

        return points


def swept_minimum(a, b):
    """Compute minimum relative distance over polygonal time intervals.

    Args:
        a: N-by-2 world meter samples, N >= 2, on the common timestamp grid.
        b: Corresponding N-by-2 world meter samples for the peer trajectory.

    Returns:
        Minimum Euclidean separation in meters, including between-sample motion.
    """

    # Minimize relative motion on each chord interval, including crossings between sample endpoints.
    r = a - b
    delta = np.diff(r, axis=0)
    fraction = np.clip(
        -np.sum(r[:-1] * delta, axis=1) / np.maximum(np.sum(delta * delta, axis=1), 1e-15),
        0,
        1,
    )

    return float(np.min(np.linalg.norm(r[:-1] + fraction[:, None] * delta, axis=1)))


class TimedReservations:
    """Own prioritized swept-disc plans on the shared phase clock.

    homes maps active IDs to world-XY meter tuples. plans retains committed
    round-trip references. Only the simulation thread advances/commits searches;
    this table does not implement atomic token release or timeout lock clearing.
    """

    def __init__(self, graph, homes, config):
        """Initialize the timed plan table and inflated reservation radius.

        Args:
            graph: World-XY route graph.
            homes: Robot ID to world (x_m, y_m) parking position.
            config: Effective SI sampling, envelope, slot and horizon settings.
        """

        self.graph = graph
        self.homes = homes
        self.config = config

        self.plans = {}

        self.sample_s = config.get('reservation_sample_s', 0.1)
        self.radius = config['radius_m'] + config.get('tracking_envelope_m', 0.07)

        self.max_wait = 0.0

    def search(self, robot, route, now, limits, services, service_s, speed_limit=None):
        """Search departure candidates incrementally without committing a plan.

        Args:
            robot: Active robot ID.
            route: Round-trip graph node IDs.
            now: Requested departure phase time in seconds.
            limits: Kinematic speed/acceleration/jerk profile in SI units.
            services: Route target indices requiring service.
            service_s: Station hold duration in phase seconds.
            speed_limit: Optional scenario edge speed override in m/s.

        Yields:
            None after a conflicting candidate so callers can bound work per tick.

        Returns:
            An uncommitted Trajectory through StopIteration.value on success.

        Raises:
            ValueError: If parked robots obstruct the route or no departure fits.

        A suspended search must restart if the plan set changes. Both advancement
        and commit remain on the simulation thread; no hard wall-clock bound is implied.
        """

        step = self.config.get('departure_slot_s', 0.5)
        horizon = self.config.get('planning_horizon_s', 900.0)

        prototype = Trajectory(route, self.graph, now, limits, services, service_s, speed_limit)

        # An unplanned robot remains parked; shifting departure cannot avoid its stationary
        # footprint.
        for other, home in self.homes.items():
            if other == robot or other in self.plans:
                continue

            for segment in prototype.segments:
                dx, dy = (segment.b[0] - segment.a[0], segment.b[1] - segment.a[1])
                length2 = dx * dx + dy * dy
                u = max(
                    0.0,
                    min(
                        1.0,
                        (
                            ((home[0] - segment.a[0]) * dx + (home[1] - segment.a[1]) * dy)
                            / max(length2, 1e-15)
                        ),
                    ),
                )

                if math.dist(home, (segment.a[0] + u * dx, segment.a[1] + u * dy)) < 2 * self.radius:
                    raise ValueError(f'Route obstructed by parked {other}')

        for offset in np.arange(0, horizon + step / 2, step):
            plan = Trajectory(
                route,
                self.graph,
                now + float(offset),
                limits,
                services,
                service_s,
                speed_limit,
            )
            end = max([plan.end] + [p.end for r, p in self.plans.items() if r != robot])
            times = np.linspace(now, end, max(2, math.ceil((end - now) / self.sample_s) + 1))
            candidate = plan.samples(times)

            conflict = False

            for other, home in self.homes.items():
                if other == robot:
                    continue

                existing = self.plans.get(other)
                points = existing.samples(times) if existing else np.tile(home, (len(times), 1))
                # Inflate separation for curvature between samples in addition to the tracking
                # envelope.
                chord_error = self.config['acceleration_mps2'] * self.sample_s ** 2 / 4

                if swept_minimum(candidate, points) < 2 * self.radius + chord_error:
                    conflict = True
                    break

            if not conflict:
                return plan

            # Return control after a rejected candidate so the simulation thread can enforce its
            # work budget.
            yield None

        raise ValueError(f'No collision-free departure within {horizon:g}s; adjust tasks/layout')

    def commit(self, robot: str, plan: Trajectory, requested_start_s: float) -> None:
        """Publish a validated current search result on the simulation thread.

        Args:
            robot: Active robot ID.
            plan: Collision-checked trajectory against the current plan set.
            requested_start_s: Original requested departure phase seconds for wait metrics.

        The caller must restart stale searches; this method does not recheck conflicts.
        """

        self.plans[robot] = plan
        self.max_wait = max(self.max_wait, plan.start - requested_start_s)

    def reserve(self, robot, route, now, limits, services, service_s, speed_limit=None):
        """Synchronously search and commit for offline callers using the same contract.

        Args:
            robot: Active robot ID.
            route: Round-trip node IDs.
            now: Requested departure phase seconds.
            limits: SI speed/acceleration/jerk profile.
            services: Target route indices requiring a service hold.
            service_s: Service duration in phase seconds.
            speed_limit: Optional edge speed override in m/s.

        Returns:
            The committed Trajectory.

        Raises:
            ValueError: If search cannot find a valid plan.
        """

        search = self.search(robot, route, now, limits, services, service_s, speed_limit)

        while True:
            try:
                next(search)
            except StopIteration as completed:
                self.commit(robot, completed.value, now)
                return completed.value
