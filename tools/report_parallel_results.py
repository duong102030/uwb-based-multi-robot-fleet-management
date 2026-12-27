"""Validate the recorded timed-mode matrix and generate a separate evidence summary."""

from pathlib import Path
import argparse
import hashlib
import json
import sys

# Preserve direct-script and module invocation without importing simulator packages.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from config.validation import load_json
from tools.evidence import (
    default_report_path,
    load_records,
    require_backend,
    require_cases,
    validate_junit,
    write_json_new,
    write_text_new,
)

MOCK_SCENARIOS = {"demo", "demo_legacy", "tc04_head_on", "tc05_obstacle", "tc07_transport"}


def validate_interactive(report: dict) -> None:
    """Require the recorded native interactive task and pause/resume checks.

    Args:
        report: CoppeliaSim interactive report with receipt/metrics fields.

    Raises:
        ValueError: For incomplete backend, task completion or safety evidence.

    This validates a historical input document, not the currently checked-out code.
    """

    if report.get("backend") != "coppelia" or any(report.get(key) is not True for key in (
        "accepted", "http_tasks_applied", "pause_resume_verified",
    )):
        raise ValueError("Interactive evidence is incomplete or rejected")

    metrics = report.get("metrics", {})

    if (
        metrics.get('accepted') is not True
        or metrics.get('tasks_completed') != 3
        or metrics.get('tasks_total') != 3
    ):
        raise ValueError("Interactive tasks did not complete")
    if any(
        metrics.get(key) != 0
        for key in ('collision_count', 'native_collision_count', 'reservation_violations')
    ):
        raise ValueError("Interactive safety checks failed")


def main() -> None:
    """Validate the recorded timed matrix and write a new aggregation directory.

    CLI inputs select native/mock/interactive/JUnit files. Case completeness,
    concurrency, safety and executed tests are checked before output creation.
    Input hashes are recorded; no simulator run or source-current claim is made.
    """

    parser = argparse.ArgumentParser()
    parser.add_argument(
        '--native-report',
        type=Path,
        default=ROOT / 'results/parallel_coppelia.json',
    )
    parser.add_argument(
        '--mock-report',
        type=Path,
        default=ROOT / 'results/parallel_regression_mock.json',
    )
    parser.add_argument(
        '--interactive-report',
        type=Path,
        default=ROOT / 'results/parallel_interactive_coppelia.json',
    )
    parser.add_argument(
        '--unit-report',
        type=Path,
        default=ROOT / 'results/parallel_unit_tests.xml',
    )
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    native = load_records(args.native_report)
    mock = load_records(args.mock_report)
    require_backend(native, "coppelia", args.native_report.parent)
    require_backend(mock, "mock", args.mock_report.parent)
    require_cases(native, {("demo", seed) for seed in (42, 43, 44)})
    require_cases(mock, {(name, 42) for name in MOCK_SCENARIOS})

    for record in native:
        if (
            record.get('coordination') != 'timed'
            or record.get('tasks_completed') != 3
            or record.get('tasks_total') != 3
        ):
            raise ValueError("Timed demo evidence is incomplete")
        if record.get("max_simultaneously_moving", 0) < 3:
            raise ValueError("Timed concurrency evidence missing")

    interactive = load_json(args.interactive_report)
    validate_interactive(interactive)
    tests_executed = validate_junit(args.unit_report)
    output = args.output_dir or default_report_path("parallel_report", "")
    output.mkdir(parents=True, exist_ok=False)
    inputs = [args.native_report, args.mock_report, args.interactive_report, args.unit_report]
    summary = {
        "accepted": True, "unit_tests": tests_executed, "coppelia_demo_runs": len(native),
        "mock_regression_runs": len(mock), "interactive_verified": True,
        "inputs": {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in inputs},
    }
    lines = [
        "# Kiểm tra bộ bằng chứng timed", "",
        "Báo cáo tổng hợp các file đầu vào đã ghi nhận; không tự chứng minh source hiện tại đã đạt.", "",
        f"- Pytest thực thi đạt: {tests_executed}.",
        f"- Demo CoppeliaSim: {len(native)} lượt, seed 42/43/44, 3/3 task và 3 robot cùng chạy.",
        f"- Hồi quy mock: {len(mock)} lượt; HTTP giao task và pause/resume được kiểm từ báo cáo CoppeliaSim.", "",
        "| Seed | Duration sim (s) | Concurrent motion (s) | Collisions native/geometric |",
        "| ---: | ---: | ---: | ---: |",
    ]

    for record in native:
        lines.append(
            f'| {record['seed']} | {record['duration_sim_s']:.2f} | {record['concurrent_motion_s']:.2f} | {record['native_collision_count']}/{record['collision_count']} |',
        )

    lines += [
        '',
        'SHA-256 các đầu vào nằm trong acceptance.json. Đây là mô hình kinematic, không kiểm chứng phanh vật lý, UWB RF hoặc an toàn phần cứng.',
        '',
    ]
    write_json_new(output / "acceptance.json", summary)
    write_text_new(output / "report.md", "\n".join(lines))
    print(json.dumps({"output": str(output), **summary}, indent=2))


if __name__ == "__main__":
    main()
