"""Configure and launch CoppeliaSim using the Python standard library.

Persist installation selection locally; own only the simulator process group
created here. Configuration prompts use stderr to preserve stdout path output.
"""

from pathlib import Path
import argparse
import json
import os
import signal
import socket
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # Support direct execution from a checkout.

from tools.simulator_paths import simulator_path

SIMULATOR_EXECUTABLE = "coppeliaSim.exe" if os.name == "nt" else "coppeliaSim.sh"
SIMULATOR_CONFIG_PATH = ROOT / ".local/coppeliasim.json"
STARTUP_ATTEMPTS = 150
# Preserve the existing startup retry budget and wall-clock cleanup intervals.
STARTUP_POLL_S = 0.2
SHUTDOWN_TIMEOUT_S = 5.0
SHUTDOWN_POLL_S = 0.05


def validate_simulator_directory(directory: str) -> Path:
    """Return an absolute installation path containing an executable launch script.

    Args:
        directory: Installation directory; supports relative paths and ``~``.

    Returns:
        Resolved installation directory; no file is written or process started.

    Raises:
        ValueError: If the directory is empty.
        FileNotFoundError: If the platform executable is absent or not executable.
        OSError: If filesystem access or path resolution fails.
    """
    if not directory.strip():
        raise ValueError("Simulator directory must not be empty")
    simulator_root = Path(directory).expanduser().resolve()
    executable = simulator_root / SIMULATOR_EXECUTABLE
    if not executable.is_file() or not os.access(executable, os.X_OK):
        raise FileNotFoundError(f"Simulator executable unavailable: {executable}")
    return simulator_root


def resolve_simulator_directory(
    explicit_directory: str | None = None,
    *,
    reconfigure: bool = False,
    prompt_on_launch: bool = False,
    config_path: Path = SIMULATOR_CONFIG_PATH,
) -> Path:
    """Resolve CLI > environment > saved directory and optionally confirm at launch.

    Reconfiguration explicitly prompts instead of reading overrides or saved data.
    Invalid explicit/saved configuration raises an error without silently falling
    back. Noninteractive first runs fail with instructions rather than blocking.
    Prompt and diagnostics use stderr so stdout can carry only the selected path.

    Args:
        explicit_directory: CLI override, or None when not supplied.
        reconfigure: Ignore all existing selections and prompt to replace the file.
        prompt_on_launch: An interactive launcher detected a terminal (including Git Bash).
        config_path: Local JSON file with a string ``simulator_root`` field.

    Returns:
        Validated absolute installation directory. Only prompted input is saved.

    Raises:
        ValueError: If input/configuration is invalid, stdin is noninteractive
            when a prompt is needed, or input ends before a path is accepted.
        FileNotFoundError: If a selected installation lacks an executable script.
        OSError: If configuration cannot be read or saved. Save errors propagate
            without reporting success; invalid prompted paths are retried.
    """
    selected_directory = None
    if not reconfigure:
        if explicit_directory is not None:
            return validate_simulator_directory(explicit_directory)
        selected_directory = os.environ.get("COPPELIASIM_ROOT")
        if selected_directory is None and config_path.exists():
            configuration = json.loads(config_path.read_text(encoding="utf-8"))
            if not isinstance(configuration, dict) or not isinstance(
                configuration.get("simulator_root"), str
            ):
                raise ValueError(f"Invalid simulator configuration: {config_path}")
            selected_directory = configuration["simulator_root"]
        if selected_directory is not None and not prompt_on_launch:
            return validate_simulator_directory(selected_directory)

    if not (sys.stdin.isatty() or prompt_on_launch):
        raise ValueError(
            "Run ./open_project.sh in a terminal to input the simulator directory, "
            "or set COPPELIASIM_ROOT / --sim-dir. "
            "Use tools/with_sim.py --reconfigure --configure-only to replace saved configuration."
        )
    default_hint = f" [Enter = {selected_directory}]" if selected_directory else ""
    while True:
        print(
            f"Enter CoppeliaSim installation folder or {SIMULATOR_EXECUTABLE} path{default_hint}: ",
            end="",
            file=sys.stderr,
            flush=True,
        )
        directory = sys.stdin.readline()
        if not directory:
            raise ValueError("Simulator directory input cancelled")
        try:
            entry = directory.strip()
            if not entry and selected_directory:
                return validate_simulator_directory(selected_directory)
            if len(entry) >= 2 and entry[0] == entry[-1] and entry[0] in ("\"", "'"):
                entry = entry[1:-1]
            candidate = Path(entry).expanduser()
            if candidate.name == SIMULATOR_EXECUTABLE or (
                os.name == "nt" and candidate.name.lower() == SIMULATOR_EXECUTABLE
            ):
                entry = str(candidate.parent)
            simulator_root = validate_simulator_directory(entry)
        except (ValueError, OSError) as error:
            print(str(error), file=sys.stderr)
            continue
        config_path.parent.mkdir(parents=True, exist_ok=True)
        config_path.write_text(
            json.dumps({"simulator_root": str(simulator_root)}, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"Đã lưu đường dẫn vào {config_path}", file=sys.stderr)
        return simulator_root


def validate_launch(simulator_root: Path, port: int) -> Path:
    """Validate an installation and reject occupied localhost ports.

    Args:
        simulator_root: CoppeliaSim installation directory.
        port: Requested RPC port in 1..65535.

    Returns:
        Platform executable path. The port probe never terminates a listener.

    Raises:
        FileNotFoundError: For absent/nonexecutable simulator script.
        ValueError: For an out-of-range port.
        RuntimeError: If a listener already owns the requested port.
    """

    simulator_root = validate_simulator_directory(str(simulator_root))
    executable = simulator_root / SIMULATOR_EXECUTABLE
    if not 1 <= port <= 65535:
        raise ValueError("Simulator port must be in 1..65535")

    try:
        with socket.create_connection(("127.0.0.1", port), timeout=STARTUP_POLL_S):
            raise RuntimeError(f"Port {port} already in use; launcher will not stop its owner")
    except (ConnectionRefusedError, TimeoutError):
        return executable


def stop_owned_simulator(process: subprocess.Popen) -> None:
    """Terminate/reap only the launcher's recorded child process group.

    Args:
        process: Simulator child created by this launcher.

    Linux uses a TERM grace period before KILL. Windows targets the child's
    process tree by PID. Errors stopping a live owned process propagate.
    """

    if os.name == "nt":
        if process.poll() is None:
            # Select the recorded process tree, including simulator add-on children.
            result = subprocess.run(
                ["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
                stdout=subprocess.DEVNULL, timeout=SHUTDOWN_TIMEOUT_S,
            )
            if result.returncode and process.poll() is None:
                raise OSError(f"Could not stop owned simulator PID {process.pid}")
        process.wait(timeout=SHUTDOWN_TIMEOUT_S)
        return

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

        time.sleep(SHUTDOWN_POLL_S)
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    process.wait()


def main() -> int:
    """Parse launcher CLI, run its command after RPC startup and clean up its group.

    Returns:
        Zero after --configure-only prints the resolved directory, otherwise the
        child command exit status. A failed child is never converted to success.

    Raises:
        RuntimeError: If simulator exits before its listener becomes available.
        TimeoutError: If RPC startup exhausts the polling retry budget.
        OSError: For launch/cleanup failures. Existing primary errors are preserved.
        SystemExit: For CLI/configuration errors (code 2), or help (code 0).

    Normal launch creates a new diagnostic log. Configuration-only mode may save
    prompted input but never starts a process, probes a port or creates a log.
    Preexisting simulator sessions are not owned by this launcher.
    """

    parser = argparse.ArgumentParser()
    parser.add_argument(
        '--sim-dir',
        help="Override the environment or saved simulator directory for this run",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--open-project", action="store_true", help="Open the saved scene and wait for GUI exit")
    mode.add_argument(
        "--configure-only",
        action="store_true",
        help="Resolve the installation and print its path without launching",
    )
    parser.add_argument(
        "--reconfigure",
        action="store_true",
        help="Prompt again and replace the saved installation directory",
    )
    parser.add_argument("--port", type=int, default=23000)
    parser.add_argument("--prompt-path", action="store_true", help="Prompt on a terminal detected by the calling shell")
    parser.add_argument("--gui", action="store_true", default=True, help="Validated GUI mode")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command

    if args.open_project and command:
        parser.error("--open-project does not take a controller command")
    if not command and not args.configure_only and not args.open_project:
        parser.error("Provide command after --")

    try:
        simulator_root = resolve_simulator_directory(
            args.sim_dir,
            reconfigure=args.reconfigure,
            prompt_on_launch=args.prompt_path or (sys.stdin.isatty() and not args.configure_only),
        )
    except (ValueError, OSError) as error:
        parser.error(f"{error}. To enter a new path, use --reconfigure --configure-only")
    if args.configure_only:
        print(simulator_root)
        return 0
    executable = validate_launch(simulator_root, args.port)
    environment = os.environ.copy()
    python_executable = Path(sys.executable)
    python_bin = simulator_path(python_executable.parent) if os.name == "nt" else str(python_executable.parent)
    environment["PATH"] = python_bin + os.pathsep + environment["PATH"]
    simulator_command = [
        str(executable),
        f"-GzmqRemoteApi.rpcPort={args.port}",
        f"-GdefaultPython={sys.executable}",
        # CoppeliaSim 4.10's Python wrapper splits this value into words. The
        # executable basename resolves via the venv-first PATH even with spaces.
        f"-Gpython={python_executable.name}",
        "-GpreferredSandboxLang=lua",
        "-GzmqRemoteApi.verbose=0",
    ]
    # The supervisor handles Ctrl+C. Isolate the simulator so it remains alive
    # until its owned children can be stopped together on either platform.
    process_options = (
        {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
        if os.name == "nt"
        else {"start_new_session": True}
    )
    if args.open_project:
        simulator_command.append(simulator_path(ROOT / "simulation/warehouse.ttt"))
        process = subprocess.Popen(
            simulator_command, cwd=simulator_root, env=environment,
            **process_options,
        )
        try:
            return process.wait()
        finally:
            if process.poll() is None:
                stop_owned_simulator(process)

    results = ROOT / "results"
    results.mkdir(exist_ok=True)
    # A new log per launcher avoids replacing another run's diagnostics.
    log_path = results / f"simulator_{args.port}_{time.time_ns()}.log"
    print(f"Simulator log: {log_path}", file=sys.stderr, flush=True)

    with log_path.open("x") as log:
        process = subprocess.Popen(
            simulator_command,
            cwd=simulator_root,
            env=environment,
            stdout=log,
            stderr=subprocess.STDOUT,
            **process_options,
        )
        primary_error = None

        try:
            for _ in range(STARTUP_ATTEMPTS):
                if process.poll() is not None:
                    raise RuntimeError(f"Simulator exited before RPC startup; see {log_path}")

                try:
                    with socket.create_connection(
                        ("127.0.0.1", args.port), timeout=STARTUP_POLL_S
                    ):
                        break
                except (ConnectionRefusedError, TimeoutError):
                    time.sleep(STARTUP_POLL_S)
            else:
                startup_timeout_s = STARTUP_ATTEMPTS * STARTUP_POLL_S
                raise TimeoutError(
                    f"Simulator did not start within the startup retry budget "
                    f"({startup_timeout_s:g} s polling delay); see {log_path}"
                )

            return subprocess.call(command, cwd=ROOT, env=environment)
        except BaseException as error:
            primary_error = error
            raise
        finally:
            try:
                stop_owned_simulator(process)
            except (OSError, subprocess.TimeoutExpired) as cleanup_error:
                if primary_error is None:
                    raise

                primary_error.add_note(f"Owned simulator cleanup failed: {cleanup_error}")


if __name__ == "__main__":
    sys.exit(main())
