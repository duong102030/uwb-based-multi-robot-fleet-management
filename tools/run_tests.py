"""Run classified tests and scenario suites with isolated Python coverage evidence.

Requires the pinned development dependencies. GUI levels launch only an owned
simulator; frontend logic requires Node.js and does not measure Python coverage.
"""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
from xml.etree.ElementTree import ParseError

# Direct script execution must resolve the shared repository evidence validator.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.evidence import validate_junit

COVERAGE_CONFIG = ROOT / ".coveragerc"
# Match the existing scene RPC and interactive validation tool defaults.
DEFAULT_RPC_PORT = 23000
DEFAULT_DASHBOARD_PORT = 18080
LEVELS = (
    "unit", "integration", "python", "system-mock", "system-coppelia",
    "interactive-mock", "interactive-coppelia", "scene", "frontend", "all",
)


def build_test_command(
    level: str,
    output_path: Path,
    seeds: list[int],
    scenarios: list[str] | None,
    port: int,
    dashboard_port: int = DEFAULT_DASHBOARD_PORT,
) -> list[str]:
    """Build a measured Python command or a standalone frontend check.

    Args:
        level: One concrete test level, excluding the orchestration level all.
        output_path: New directory for this stage's evidence.
        seeds: Reproducible scenario seeds.
        scenarios: Explicit scenario names, or None for the default suite.
        port: Local RPC port used by both the launcher and its child runner.
        dashboard_port: Local HTTP port for interactive system checks.

    Returns:
        Argument vector; no shell interpolation or process launch is performed.

    Raises:
        ValueError: If the level is unsupported.
    """
    if level == "frontend":
        return ["node", str(ROOT / "tests/run_dashboard_logic.cjs")]

    command = [
        sys.executable, "-m", "coverage", "run",
        f"--rcfile={COVERAGE_CONFIG}", f"--context={level}",
    ]
    if level in ("unit", "integration", "python"):
        command += ["-m", "pytest", "-q", f"--junitxml={output_path / 'junit.xml'}"]
        if level != "python":
            command += ["-m", level]
        return command

    if level in ("system-mock", "system-coppelia"):
        backend = "mock" if level == "system-mock" else "coppelia"
        test_command = [
            str(ROOT / "tools/run_suite.py"), "--backend", backend,
            "--report", str(output_path / "suite.json"), "--port", str(port),
            "--seeds", *map(str, seeds),
        ]
        if scenarios is not None:
            test_command += ["--scenarios", *scenarios]
    elif level in ("interactive-mock", "interactive-coppelia"):
        backend = "mock" if level == "interactive-mock" else "coppelia"
        test_command = [
            str(ROOT / "tools/validate_interactive.py"), "--backend", backend,
            "--port", str(port), "--dashboard", str(dashboard_port),
            "--report", str(output_path / "interactive.json"),
        ]
    elif level == "scene":
        test_command = [
            str(ROOT / "tools/validate_scene.py"), "--port", str(port),
            "--report", str(output_path / "scene.json"),
        ]
    else:
        raise ValueError(f"Unsupported test level: {level}")

    if level in ("system-coppelia", "interactive-coppelia", "scene"):
        command += [
            str(ROOT / "tools/with_sim.py"), "--gui", "--port", str(port),
            "--", sys.executable,
        ]
    return command + test_command


def create_coverage_reports(
    output_path: Path,
    environment: dict[str, str],
    data_paths: list[Path] | None = None,
) -> int:
    """Combine preserved process shards and export terminal, HTML, XML and JSON.

    Args:
        output_path: Stage directory containing only this run's coverage shards.
        environment: Child environment with an absolute COVERAGE_FILE path.
        data_paths: Stage directories to combine, or None for the current stage.

    Returns:
        Zero on success, otherwise the first coverage command's failure code.
        Missing data is an error; no report is replaced with fabricated coverage.
    """
    coverage_command = [sys.executable, "-m", "coverage"]
    report_commands = [
        ["combine", "--keep", *map(str, data_paths or [])],
        ["report"],
        ["xml", "-o", str(output_path / "coverage.xml")],
        ["json", "-o", str(output_path / "coverage.json")],
        ["html", "-d", str(output_path / "html")],
    ]
    for arguments in report_commands:
        result = subprocess.run(
            coverage_command + arguments, cwd=ROOT, env=environment,
            capture_output=True, encoding="utf-8",
        )
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
        if arguments == ["report"]:
            (output_path / "coverage.txt").write_text(result.stdout, encoding="utf-8")
        if result.returncode:
            return result.returncode
    return 0


def run_test_stage(
    level: str,
    output_path: Path,
    seeds: list[int],
    scenarios: list[str] | None,
    port: int,
    dashboard_port: int = DEFAULT_DASHBOARD_PORT,
) -> dict:
    """Execute one test level, preserving test failure even if reports succeed.

    Args:
        level: Concrete test level to execute.
        output_path: Stage directory that must not already exist.
        seeds: Scenario seeds; ignored by non-scenario levels.
        scenarios: Scenario selection; None uses the suite defaults.
        port: Simulator RPC port; ignored by non-simulator levels.
        dashboard_port: HTTP port for interactive system checks.

    Returns:
        Stage record with the command, test/report exit codes and accepted flag.
        Pytest stages also record JUnit validity and the executed test count.

    Raises:
        OSError: If the evidence directory cannot be created or written.
    """
    output_path.mkdir(parents=True, exist_ok=False)
    environment = os.environ.copy()
    environment["PYTHONIOENCODING"] = "utf-8"
    environment["COVERAGE_FILE"] = str(output_path / ".coverage")
    environment["COVERAGE_RCFILE"] = str(COVERAGE_CONFIG)
    command = build_test_command(
        level, output_path, seeds, scenarios, port, dashboard_port
    )
    print(f"Test level: {level}\nEvidence: {output_path}", flush=True)
    record = {"level": level, "command": command, "python_coverage": level != "frontend"}
    try:
        if level == "frontend":
            result = subprocess.run(
                command, cwd=ROOT, env=environment, capture_output=True, encoding="utf-8"
            )
            (output_path / "frontend.txt").write_text(
                result.stdout + result.stderr, encoding="utf-8"
            )
            print(result.stdout, end="")
            print(result.stderr, end="", file=sys.stderr)
        else:
            result = subprocess.run(command, cwd=ROOT, env=environment)
        test_exit_code = result.returncode
    except OSError as error:
        record["error"] = str(error)
        test_exit_code = 1

    junit_valid = True
    if level in ("unit", "integration", "python"):
        # Collection-only pytest can exit successfully without executing tests.
        try:
            record["executed_tests"] = validate_junit(output_path / "junit.xml")
        except (OSError, ParseError, ValueError) as error:
            junit_valid = False
            record["junit_error"] = str(error)
            print(f"Invalid JUnit evidence: {error}", file=sys.stderr)
        record["junit_valid"] = junit_valid

    report_exit_code = (
        create_coverage_reports(output_path, environment) if level != "frontend" else 0
    )
    record.update(
        test_exit_code=test_exit_code,
        report_exit_code=report_exit_code,
        accepted=test_exit_code == 0 and report_exit_code == 0 and junit_valid,
    )
    (output_path / "summary.json").write_text(
        json.dumps(record, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    return record


def main() -> int:
    """Run selected levels with fresh evidence destinations.

    Returns:
        Zero only if every requested stage and coverage export succeeds; else 1.

    Raises:
        SystemExit: For CLI errors, including reused evidence destinations.
        OSError: For evidence filesystem failures.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--level", choices=LEVELS, default="python",
        help="all runs unit, integration and system-mock; other levels are explicit",
    )
    parser.add_argument("--output", type=Path, help="New evidence directory")
    parser.add_argument("--seeds", nargs="+", type=int, default=[42])
    parser.add_argument("--scenarios", nargs="+")
    parser.add_argument("--port", type=int, default=DEFAULT_RPC_PORT)
    parser.add_argument("--dashboard", type=int, default=DEFAULT_DASHBOARD_PORT)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("RPC port must be in 1..65535")
    if not 1 <= args.dashboard <= 65535:
        parser.error("Dashboard port must be in 1..65535")
    if args.scenarios and args.level not in ("system-mock", "system-coppelia", "all"):
        parser.error("--scenarios requires a system level or all")

    run_timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output_path = (
        args.output or ROOT / "results" / f"{run_timestamp}_tests_{args.level}"
    ).resolve()
    if output_path.exists():
        parser.error(f"Evidence destination already exists: {output_path}")
    output_path.mkdir(parents=True, exist_ok=False)

    # GUI and Node.js are explicit opt-in prerequisites, not silently skipped checks.
    levels = ["unit", "integration", "system-mock"] if args.level == "all" else [args.level]
    records = [
        run_test_stage(
            level, output_path / level, args.seeds, args.scenarios,
            args.port, args.dashboard,
        )
        for level in levels
    ]
    combined_report_exit_code = 0
    if args.level == "all":
        environment = os.environ.copy()
        environment["PYTHONIOENCODING"] = "utf-8"
        environment["COVERAGE_FILE"] = str(output_path / ".coverage")
        environment["COVERAGE_RCFILE"] = str(COVERAGE_CONFIG)
        combined_report_exit_code = create_coverage_reports(
            output_path, environment, [output_path / level for level in levels]
        )
    accepted = all(record["accepted"] for record in records) and combined_report_exit_code == 0
    (output_path / "summary.json").write_text(
        json.dumps({
            "accepted": accepted,
            "combined_report_exit_code": combined_report_exit_code,
            "stages": records,
        }, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Test summary: {output_path / 'summary.json'}", flush=True)
    return 0 if accepted else 1


if __name__ == "__main__":
    sys.exit(main())
