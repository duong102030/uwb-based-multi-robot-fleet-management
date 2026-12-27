"""Independent simulator-truth evaluator and per-run evidence files (SI units)."""

from contextlib import ExitStack
from importlib.metadata import version
from pathlib import Path
import csv
import json
import math
import platform

from adapters.geometry import clearance, warehouse_half_extents
from robot.safety_controller import circle_rect_clearance


class RunLogger:
    """Own run output streams and independent simulator-truth metrics.

    c stores effective robot configuration in SI units. The main thread calls
    observe; truth is used only for sensing-independent evaluation and aligned
    error metrics. ExitStack owns streams; close is safe to call after finish.
    Per-run files are new evidence, never replacements for historical runs.
    """

    def __init__(self, out, world, config, scenario, manifest):
        """Create a new run directory and open telemetry/event streams.

        Args:
            out: New output directory; existing paths are rejected.
            world: Warehouse geometry in world meters.
            config: Effective SI robot configuration, retained as c.
            scenario: Effective scenario stored in the manifest.
            manifest: Adapter software/scene identity metadata.

        Raises:
            FileExistsError: If output already exists.
            OSError: On output failure; acquired streams are closed.
            Exception: Dependency metadata/serialization errors propagate after cleanup.
        """

        self.out = Path(out)
        self.out.mkdir(parents=True, exist_ok=False)
        self.world = world
        self.c = config
        self.resources = ExitStack()

        try:
            self.events = self.resources.enter_context((self.out / 'events.jsonl').open('w'))
            self.telemetry = self.resources.enter_context((self.out / 'telemetry.csv').open('w', newline='', encoding='utf-8'))
            telemetry_fields = [
                'time_s', 'robot_id', 'task_id', 'state', 'safety_stop',
                'gt_x', 'gt_y', 'gt_yaw', 'est_x', 'est_y',
                'measurement_s', 'receipt_s', 'source', 'yaw_source', 'valid',
                'uncertainty_m', 'vx', 'vy', 'wz', 'clearance_m', 'aligned_error_m',
                'phase_s', 'payload_kg', 'speed_mps', 'd_safety_m', 'forward_gap_m', 'leader',
            ]
            self.writer = csv.DictWriter(self.telemetry, fieldnames=telemetry_fields)
            self.min_robot_gap = float('inf')
            self.max_moving = 0
            self.concurrent_s = 0.0
            self.max_speed = 0.0
            self.writer.writeheader()
            self.min_clearance = float('inf')
            self.collisions = 0
            self.contacts = set()
            self.native_contacts = set()
            self.native_collisions = 0
            self.violations = 0
            self.errors = []
            self.samples = set()
            self.violation_contacts = set()
            self.event_counts = {}
            run_manifest = {
                'scenario': scenario, 'warehouse': world, 'robots': config,
                'software': manifest, 'python': platform.python_version(),
                'dependencies': {
                    name: version(name)
                    for name in ['coppeliasim-zmqremoteapi-client', 'pyzmq', 'cbor2', 'numpy']
                },
            }
            (self.out / 'manifest.json').write_text(
                json.dumps(run_manifest, indent=2, allow_nan=False),
            )
        except BaseException:
            self.resources.close()
            raise

    def event(self, now: float, kind: str, robot: str | None, **payload) -> None:
        """Append one simulation-time event; flush for crash investigation."""

        self.events.write(
            (
                json.dumps(
                    {'timestamp_sim_s': round(now, 6), 'type': kind, 'robot_id': robot, **payload},
                    allow_nan=False,
                )
                + '\n'
            ),
        )
        self.events.flush()
        self.event_counts[kind] = self.event_counts.get(kind, 0) + 1

    def observe(self, now, truth, fleet, commands, obstacle, native_contacts=()):
        """Evaluate one snapshot without correcting navigation state.

        Args:
            now: Simulation timestamp in seconds.
            truth: Robot world [x_m, y_m, yaw_rad] actual pose vectors.
            fleet: Controller state; atomic and timed validity are evaluated separately.
            commands: World [vx_mps, vy_mps, yaw_rate_radps], used for concurrency metrics.
            obstacle: Active world obstacle record, or None.
            native_contacts: Simulator-reported robot/object alias pairs.

        Collision/violation counts track contact onset, not repeated ticks. Appends
        telemetry and measurement-time aligned error samples; does not step simulation.
        """

        radius = self.c['radius_m']
        contacts = set()
        violations = set()
        moving = sum((math.hypot(*cmd[:2]) > 0.05 for cmd in commands.values()))
        self.max_moving = max(self.max_moving, moving)

        if moving >= 2:
            self.concurrent_s += self.c['dt_s']

        self.max_speed = max(self.max_speed, max((math.hypot(*cmd[:2]) for cmd in commands.values()), default=0.0))
        ids = list(truth)

        for i, r in enumerate(ids):
            p = truth[r]
            a = fleet.agents[r]
            est = fleet.poses[r]
            d = clearance(p, radius, self.world, [q for rid, q in truth.items() if rid != r], obstacle)
            self.min_clearance = min(self.min_clearance, d)

            for rack in self.world['racks']:
                if circle_rect_clearance(*p[:2], radius, rack) < 0:
                    contacts.add((r, rack['id']))

            half_x_m, half_y_m = warehouse_half_extents(self.world)

            if half_x_m - abs(p[0]) - radius < 0 or half_y_m - abs(p[1]) - radius < 0:
                contacts.add((r, 'wall'))

            if (
                obstacle
                and (
                    math.hypot(p[0] - obstacle['x'], p[1] - obstacle['y'])
                    < radius + obstacle['radius_m']
                )
            ):
                contacts.add((r, 'obstacle'))

            for other in ids[i + 1:]:
                q = truth[other]
                self.min_robot_gap = min(self.min_robot_gap, math.hypot(p[0] - q[0], p[1] - q[1]) - 2 * radius)

                if math.hypot(p[0] - q[0], p[1] - q[1]) < 2 * radius:
                    contacts.add((r, other))

            if hasattr(fleet, 'reservation_valid'):
                if not fleet.reservation_valid(r, p):
                    violations.add((r, 'trajectory'))

            for z, v in ({} if hasattr(fleet, 'reservation_valid') else self.world['zones']).items():
                if (
                    abs(p[0] - v['x']) < v['half_size'] + radius
                    and abs(p[1] - v['y']) < v['half_size'] + radius
                ):
                    reservation = fleet.traffic.table.resources.get('zone:' + z)

                    if not reservation or reservation.owner != r:
                        violations.add((r, z))

            error = None
            key = (r, est.measured_s)

            if est.truth_x is not None:
                error = math.hypot(est.x - est.truth_x, est.y - est.truth_y)

                if key not in self.samples:
                    self.samples.add(key)
                    self.errors.append(error)

            cmd = commands[r]
            cruise = getattr(fleet, 'cruise', {}).get(r, {})
            # Row order is the public CSV layout; timestamps use simulation seconds.
            values = [
                round(now, 6), r, a.status.task_id, a.status.state, a.status.safety_stop,
                *p, est.x, est.y, est.measured_s, est.received_s, est.source,
                'simulator', est.valid, est.uncertainty_m, *cmd, d, error,
                getattr(fleet, 'observation_phase', now), (a.task or {}).get('payload_kg', 0),
                math.hypot(*cmd[:2]), cruise.get('d_safety_m'), cruise.get('gap_m'), cruise.get('leader'),
            ]
            self.writer.writerow(dict(zip(self.writer.fieldnames, values)))

        native = set((tuple(p) for p in native_contacts))

        for pair in native - self.native_contacts:
            self.native_collisions += 1
            self.event(now, 'NATIVE_COLLISION', pair[0], other=pair[1])

        self.native_contacts = native

        for pair in contacts - self.contacts:
            self.collisions += 1
            self.event(now, 'COLLISION', pair[0], other=pair[1])

        for pair in violations - self.violation_contacts:
            self.violations += 1
            self.event(now, 'RESERVATION_VIOLATION', pair[0], resource=pair[1])

        self.contacts = contacts
        self.violation_contacts = violations

    def finish(self, fleet, duration: float, expected_fault: bool = False) -> dict:
        """Close streams and save final task/collision/acceptance evidence.

        Args:
            fleet: Final controller task and reservation state.
            duration: Total elapsed simulation seconds.
            expected_fault: Use the existing FAULT/BLOCKED criterion instead of all tasks.

        Returns:
            Metrics dictionary; nominal acceptance requires all tasks and no contacts
            or reservation violations. Fault scenarios require fault/blocked state.

        Raises:
            OSError: If closing streams or writing final evidence fails.
        """

        completed = len(fleet.completed)
        total = len(fleet.s['tasks'])
        safe = self.collisions == 0 and self.native_collisions == 0 and (self.violations == 0)
        faults = [r for r, a in fleet.agents.items() if a.status.state == 'FAULT']
        fault_ok = bool(faults) and any((v.state == 'BLOCKED' for v in fleet.traffic.table.resources.values()))
        accepted = safe and (fault_ok if expected_fault else completed == total and not faults)
        metrics = {
            'minimum_robot_gap_m': None if math.isinf(self.min_robot_gap) else self.min_robot_gap,
            'max_simultaneously_moving': self.max_moving,
            'concurrent_motion_s': self.concurrent_s,
            'maximum_speed_mps': self.max_speed,
            'coordination': fleet.s.get('coordination', 'atomic'),
            'accepted': accepted, 'tasks_total': total, 'tasks_completed': completed,
            'task_success_rate': completed / total if total else 1,
            'duration_sim_s': duration,
            'throughput_tasks_per_hour': completed / max(duration, 1e-9) * 3600,
            'collision_count': self.collisions, 'native_collision_count': self.native_collisions,
            'reservation_violations': self.violations,
            'minimum_clearance_m': None if math.isinf(self.min_clearance) else self.min_clearance,
            'localization_rmse_m': math.sqrt(sum(e * e for e in self.errors) / len(self.errors)) if self.errors else None,
            'max_reservation_wait_s': fleet.traffic.max_wait, 'faults': faults,
            'blocked_resources': sum(v.state == 'BLOCKED' for v in fleet.traffic.table.resources.values()),
            'event_counts': self.event_counts,
        }
        self.close()
        (self.out / 'metrics.json').write_text(
            json.dumps(metrics, indent=2, allow_nan=False) + '\n',
        )

        with (self.out / 'tasks.csv').open('w', newline='', encoding='utf-8') as f:
            fields = ['task_id', 'robot_id', 'assigned_s', 'completed_s', 'duration_s', 'waiting_s']
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(fleet.completed)

        return metrics

    def close(self) -> None:
        """Close owned streams, including when startup/runtime logging fails."""

        self.resources.close()
