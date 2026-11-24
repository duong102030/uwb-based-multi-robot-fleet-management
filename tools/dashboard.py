"""Local HTTP dashboard: request threads enqueue, simulation thread applies commands.

Only explicitly listed assets are served. Snapshots use simulation timestamps,
world-frame XY/yaw and SI measurements. APPLIED is not task completion.
"""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import errno
import json
import math
import queue
import threading
import uuid

from config.validation import parse_finite_float, reject_json_constant

ASSET_ROOT = Path(__file__).resolve().parents[1] / "dashboard"
STATIC_ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}
COMMAND_QUEUE_CAPACITY = 128
RECEIPT_CAPACITY = 256
MAX_BODY_BYTES = 8192
REQUEST_TIMEOUT_S = 5
PREFERRED_DASHBOARD_PORT = 8080


class Dashboard:
    """Own a bounded command queue and immutable-by-publication HTTP snapshots."""

    def __init__(self, port: int | None):
        """Start the owned localhost HTTP server without accessing fleet state.

        Args:
            port: Fixed listener port, 0 for an OS-assigned port, or None to
                prefer 8080 and let the OS assign a port if 8080 is unavailable.

        Raises:
            OSError: If the address cannot be bound.

        HTTP request threads only enqueue commands/read synchronized publications.
        """

        self.lock = threading.Lock()
        self.data = {}
        self.commands = queue.Queue(maxsize=COMMAND_QUEUE_CAPACITY)
        self.receipts = {}
        dashboard = self

        class Handler(BaseHTTPRequestHandler):
            """Serve snapshots/assets and enqueue commands without fleet access."""

            def setup(self):
                """Bound incomplete body reads so clients cannot strand request threads."""

                super().setup()
                self.connection.settimeout(REQUEST_TIMEOUT_S)

            def reply_bytes(self, status: int, body: bytes, content_type: str) -> None:
                """Send a non-cacheable response on this request's connection.

                Args:
                    status: HTTP response status code.
                    body: Already encoded bytes.
                    content_type: Explicit MIME type, optionally with charset.

                Disconnected viewers do not invalidate fleet state or command receipts.
                """

                try:
                    self.send_response(status)
                    self.send_header("Content-Type", content_type)
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    # Closing a browser does not invalidate the simulation or its receipt.
                    return

            def reply(self, status: int, body: dict) -> None:
                """Encode strict JSON and send it without publishing NaN/Infinity.

                Args:
                    status: HTTP response status code.
                    body: JSON-serializable response object.

                Raises:
                    ValueError: If response values cannot be serialized as finite JSON.
                """

                encoded = json.dumps(body, allow_nan=False).encode()
                self.reply_bytes(status, encoded, "application/json")

            def do_GET(self):
                """Serve only the state endpoint and explicit static asset whitelist."""

                if self.path == "/api/state":
                    with dashboard.lock:
                        body = {**dashboard.data, "commands": dict(dashboard.receipts)}

                    self.reply(200, body)
                elif self.path in STATIC_ASSETS:
                    filename, content_type = STATIC_ASSETS[self.path]

                    try:
                        body = (ASSET_ROOT / filename).read_bytes()
                    except OSError:
                        self.reply(500, {"error": "Dashboard asset unavailable"})
                        return

                    self.reply_bytes(200, body, content_type)
                else:
                    self.reply(404, {"error": "Unknown endpoint"})

            def do_POST(self):
                """Validate and enqueue one HTTP command without accessing fleet mutations.

                Replies:
                    202: A bounded queue accepted the command; receipt is QUEUED only.
                    400/403/404/408/415: Invalid body/origin/path/timeout/content type.
                    429: Queue/receipt capacity cannot accept another command.

                The simulation thread later applies/rejects it through Dashboard.drain.
                All errors shown here are request errors, not task-completion outcomes.
                """

                if self.path not in ("/api/tasks", "/api/pause"):
                    self.reply(404, {"error": "Unknown endpoint"})
                    return

                origin = self.headers.get("Origin")

                if origin and urlsplit(origin).netloc != self.headers.get("Host"):
                    self.reply(403, {"error": "Cross-origin command rejected"})
                    return

                if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                    self.reply(415, {"error": "Use application/json"})
                    return

                try:
                    length = int(self.headers.get("Content-Length", "0"))

                    if not 0 < length <= MAX_BODY_BYTES:
                        raise ValueError(f"Command body must be 1–{MAX_BODY_BYTES} bytes")

                    raw_body = self.rfile.read(length)

                    if len(raw_body) != length:
                        raise ValueError("Incomplete command body")

                    body = json.loads(
                        raw_body,
                        parse_constant=reject_json_constant,
                        parse_float=parse_finite_float,
                    )

                    if not isinstance(body, dict):
                        raise ValueError("Command must be an object")
                    if self.path == "/api/pause" and type(body.get("paused")) is not bool:
                        raise ValueError("paused must be boolean")

                    command_id = uuid.uuid4().hex

                    with dashboard.lock:
                        if not dashboard.data.get("control_enabled"):
                            raise ValueError("Use a timed coordination scenario")

                        if dashboard.commands.full() or not dashboard.make_receipt_room():
                            self.reply(429, {"error": "Command queue full"})
                            return

                        dashboard.receipts[command_id] = {"status": "QUEUED"}
                        dashboard.commands.put_nowait((command_id, self.path, body))

                    self.reply(202, {"command_id": command_id, "status": "QUEUED"})
                except (ValueError, TypeError, UnicodeError) as error:
                    self.reply(400, {"error": str(error)})
                except TimeoutError:
                    self.reply(408, {"error": "Command body timed out"})

            def log_message(self, *_args):
                """Keep polling access logs out of the runner's JSON stdout protocol."""

        bind_port = PREFERRED_DASHBOARD_PORT if port is None else port
        try:
            self.server = ThreadingHTTPServer(("127.0.0.1", bind_port), Handler)
        except OSError as error:
            if port is not None or error.errno not in (errno.EADDRINUSE, errno.EACCES):
                raise
            # Bind port zero directly so the OS selects and reserves it in one operation.
            self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            print(f"Dashboard port {bind_port} unavailable; using an available port.", flush=True)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        print(f"Dashboard: http://127.0.0.1:{self.server.server_port}", flush=True)

    def make_receipt_room(self) -> bool:
        """Evict an old terminal receipt under lock; retain all queued receipts."""

        if len(self.receipts) < RECEIPT_CAPACITY:
            return True

        for command_id, receipt in self.receipts.items():
            if receipt["status"] != "QUEUED":
                del self.receipts[command_id]

                return True

        return False

    def drain(self, fleet) -> None:
        """Apply bounded queued commands on the simulation thread before a tick.

        Args:
            fleet: Timed controller exposing submit/set_paused; atomic control is rejected.

        Updates each receipt to APPLIED or REJECTED under lock. APPLIED means the
        command applied, not that a task completed. No simulator step occurs here.
        """

        for _ in range(COMMAND_QUEUE_CAPACITY):
            try:
                command_id, path, body = self.commands.get_nowait()
            except queue.Empty:
                break

            try:
                if not hasattr(fleet, "submit"):
                    raise ValueError("Live control requires timed coordination")

                if path == "/api/tasks":
                    result = fleet.submit(body)
                else:
                    fleet.set_paused(body["paused"])
                    result = {"paused": body["paused"]}

                receipt = {"status": "APPLIED", "result": result}
            except (ValueError, KeyError, TypeError) as error:
                receipt = {"status": "REJECTED", "error": str(error)}

            with self.lock:
                self.receipts[command_id] = receipt

    def update(self, now, truth, fleet, zones, world) -> None:
        """Publish selected estimates and optional truth overlays as one snapshot.

        Args:
            now: Simulation timestamp in seconds.
            truth: World [x_m, y_m, yaw_rad] vectors for the explicit display overlay.
            fleet: Main-thread controller state; c/s retain effective configurations.
            zones: Current display-only zone state/owner records.
            world: Warehouse world geometry, graph and station aliases.

        The main thread calls this method; HTTP threads read the published snapshot
        under lock. It does not mutate the fleet or correct localization from truth.
        """

        robots = {}

        for robot_id, agent in fleet.agents.items():
            pose = fleet.poses[robot_id]
            velocity = getattr(fleet, "velocities", {}).get(robot_id, agent.nav.velocity)
            robots[robot_id] = {
                "pose": [pose.x, pose.y, pose.yaw], "ground_truth": truth[robot_id],
                "source": pose.source, "age_s": max(0., now - pose.measured_s),
                "valid": pose.valid, "uncertainty_m": pose.uncertainty_m,
                "velocity": velocity, "speed_mps": math.hypot(*velocity),
                "payload_kg": (agent.task or {}).get("payload_kg", 0),
                "state": agent.status.state, "safety": agent.status.safety_stop,
                "task": agent.status.task_id, "waiting_s": agent.wait_s,
                "route": agent.route, "cruise": getattr(fleet, "cruise", {}).get(robot_id, {}),
            }

        with self.lock:
            self.data = {
                "time_s": now, "phase_s": getattr(fleet, "observation_phase", now),
                "time_scale": getattr(fleet, "scale", 1), "paused": getattr(fleet, "paused", False),
                "fault": getattr(fleet, "fault_reason", None), "control_enabled": hasattr(fleet, "submit"),
                "robots": robots, "zones": zones, "warehouse": world,
                "robot_radius_m": fleet.c["radius_m"],
                "completed": len(fleet.completed), "total": len(fleet.s["tasks"]),
                "queue": list(fleet.scheduler.queue),
            }

    def close(self) -> None:
        """Stop and join the owned HTTP listener; do not touch other services."""

        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
