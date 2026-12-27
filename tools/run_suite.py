"""Run scenarios in child processes and save new, non-overwriting suite evidence."""

from pathlib import Path
import argparse
import json
import os
import subprocess
import sys

# This tool is also supported as `python tools/run_suite.py` from a checkout.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.evidence import default_report_path, write_json_new

SCENARIOS = [
    "tc01_single", "tc02_x1", "tc03_fifo", "tc04_head_on", "tc05_obstacle",
    "tc06_uwb_l1", "tc06_uwb_l2", "tc06_uwb_l3", "tc06_uwb_bad",
    "tc07_transport", "tc08_heartbeat", "tc10_exit_blocked", "tc12_aging", "fleet10",
]


def main() -> int:
    """Parse the scenario/seed matrix, run children and save exclusive JSON evidence.

    Returns:
        0 only when every child exits successfully with accepted=True; otherwise 2.

    Raises:
        FileExistsError: If the selected report path already exists, before any run.
        OSError: For subprocess launch or report writing failure.

    Every scenario executes in a child process. The simulator, if needed, must
    already be available through the configured port; this tool does not launch it.
    """

    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", choices=["mock", "coppelia"], default="mock")
    parser.add_argument("--seeds", nargs="+", type=int, default=[42])
    parser.add_argument("--scenarios", nargs="+", default=SCENARIOS)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--port", type=int, default=23000)
    args = parser.parse_args()
    report_path = args.report or default_report_path(f"suite_{args.backend}")

    if report_path.exists():
        raise FileExistsError(f"Report exists: {report_path}")

    reports = []

    for scenario_name in args.scenarios:
        for seed in args.seeds:
            result = subprocess.run(
                [sys.executable, str(ROOT / "main.py"), "--backend", args.backend,
                 "--scenario", scenario_name, "--seed", str(seed), "--port", str(args.port)],
                capture_output=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            )

            try:
                record = json.loads(result.stdout)

                if not isinstance(record, dict):
                    raise ValueError("Runner returned a non-object")

                record.update(backend=args.backend, scenario=scenario_name, seed=seed, exit_code=result.returncode)
                record["accepted"] = record.get("accepted") is True and result.returncode == 0
            except (ValueError, TypeError):
                record = {"backend": args.backend, "scenario": scenario_name, "seed": seed, "exit_code": result.returncode,
                          "accepted": False, "error": result.stderr or result.stdout}

            reports.append(record)
            print(
                f'{scenario_name} seed={seed}: {('PASS' if record['accepted'] else 'FAIL')}',
                flush=True,
            )

    write_json_new(report_path, reports)
    print(f"Report: {report_path}", flush=True)
    return 0 if reports and all(record["accepted"] for record in reports) else 2


if __name__ == "__main__":
    sys.exit(main())
