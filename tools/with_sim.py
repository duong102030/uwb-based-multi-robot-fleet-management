"""Launch a GUI simulator and command, then clean up only the owned process group."""

from pathlib import Path
import argparse
import os
import signal
import socket
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SIMULATOR_ROOT = "/home/rsc/Documents/Work_for_self/download/CoppeliaSim_Edu_V4_10_0_rev0_Ubuntu24_04"
STARTUP_ATTEMPTS = 150
STARTUP_POLL_S = .2
SHUTDOWN_TIMEOUT_S = 5.


def validate_launch(simulator_root: Path, port: int) -> Path:
    """Validate an installation and reject occupied localhost ports.

    Args:
        simulator_root: CoppeliaSim installation directory.
        port: Requested RPC port in 1..65535.

    Returns:
        Executable coppeliaSim.sh path; does not launch or terminate processes.

    Raises:
        FileNotFoundError: For absent/nonexecutable simulator script.
        ValueError: For an out-of-range port.
        RuntimeError: If a listener already owns the requested port.
    """

    executable = simulator_root / "coppeliaSim.sh"

    if not executable.is_file() or not os.access(executable, os.X_OK):
        raise FileNotFoundError(f"Simulator executable unavailable: {executable}")
    if not 1 <= port <= 65535:
        raise ValueError("Simulator port must be in 1..65535")

    try:
        with socket.create_connection(("127.0.0.1", port), timeout=STARTUP_POLL_S):
            raise RuntimeError(f"Port {port} already in use; launcher will not stop its owner")
    except (ConnectionRefusedError, TimeoutError):
        return executable


def stop_owned_simulator(process) -> None:
    """Terminate/reap only the launcher's recorded child process group.

    Args:
        process: Popen child created with start_new_session=True by this launcher.

    Uses a wall-clock TERM grace period before KILL; never searches/kills arbitrary
    listeners. Missing process groups are tolerated; other OS errors propagate.
    """

    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass

    deadline = time.monotonic() + SHUTDOWN_TIMEOUT_S

    while time.monotonic() < deadline:
        process.poll()

        try:
            os.killpg(process.pid, 0)
        except ProcessLookupError:
            break

        time.sleep(.05)
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    process.wait()


def main() -> int:
    """Parse launcher CLI, run its command after RPC startup and clean up its group.

    Returns:
        Child command exit status; never converts a failed child to success.

    Raises:
        RuntimeError: If simulator exits before its listener becomes available.
        TimeoutError: If the wall-clock startup deadline is exceeded.
        OSError: For launch/cleanup failures. Existing primary errors are preserved.

    Creates a new diagnostic log. It does not own preexisting simulator sessions.
    """

    parser = argparse.ArgumentParser()
    parser.add_argument(
        '--sim-dir',
        default=os.environ.get('COPPELIASIM_ROOT', DEFAULT_SIMULATOR_ROOT),
    )
    parser.add_argument("--port", type=int, default=23000)
    parser.add_argument("--gui", action="store_true", default=True, help="Validated GUI mode")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command

    if not command:
        parser.error("Provide command after --")

    simulator_root = Path(args.sim_dir)
    executable = validate_launch(simulator_root, args.port)
    results = ROOT / "results"
    results.mkdir(exist_ok=True)
    # A new log per launcher avoids replacing another run's diagnostics.
    log_path = results / f"simulator_{args.port}_{time.time_ns()}.log"
    environment = os.environ.copy()
    environment["PATH"] = str(ROOT / ".venv/bin") + os.pathsep + environment["PATH"]
    print(f"Simulator log: {log_path}", file=sys.stderr, flush=True)

    with log_path.open("x") as log:
        process = subprocess.Popen(
            [str(executable), f"-GzmqRemoteApi.rpcPort={args.port}",
             f"-GdefaultPython={sys.executable}", "-GpreferredSandboxLang=lua", "-GzmqRemoteApi.verbose=0"],
            cwd=simulator_root, env=environment, stdout=log, stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        primary_error = None

        try:
            for _ in range(STARTUP_ATTEMPTS):
                if process.poll() is not None:
                    raise RuntimeError(f"Simulator exited before RPC startup; see {log_path}")

                try:
                    with socket.create_connection(("127.0.0.1", args.port), timeout=STARTUP_POLL_S):
                        break
                except (ConnectionRefusedError, TimeoutError):
                    time.sleep(STARTUP_POLL_S)
            else:
                raise TimeoutError(f"Simulator did not start in 30 s; see {log_path}")

            return subprocess.call(command, cwd=ROOT, env=environment)
        except BaseException as error:
            primary_error = error
            raise
        finally:
            try:
                stop_owned_simulator(process)
            except OSError as cleanup_error:
                if primary_error is None:
                    raise

                primary_error.add_note(f"Owned simulator cleanup failed: {cleanup_error}")


if __name__ == "__main__":
    sys.exit(main())
