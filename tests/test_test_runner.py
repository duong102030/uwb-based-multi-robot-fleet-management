"""Test orchestration contracts and actual coverage capture from scenario children."""

import json
import os
import subprocess
import sys
from unittest.mock import Mock

import pytest

from tools import run_tests


@pytest.mark.unit
@pytest.mark.parametrize("level", ["system-coppelia", "interactive-coppelia", "scene"])
def test_simulator_commands_share_rpc_port(tmp_path, level):
    """The owned simulator and its test command must use the same selected port."""
    command = run_tests.build_test_command(level, tmp_path, [42], None, 23020)
    assert command.count("23020") == 2
    assert str(run_tests.ROOT / "tools/with_sim.py") in command
    assert command[command.index("--") + 1] == sys.executable


@pytest.mark.unit
def test_failed_test_remains_rejected_when_coverage_succeeds(tmp_path, monkeypatch):
    """Successful coverage generation must not hide a nonzero test exit code."""
    monkeypatch.setattr(run_tests.subprocess, "run", Mock(return_value=Mock(returncode=5)))
    monkeypatch.setattr(run_tests, "create_coverage_reports", Mock(return_value=0))
    record = run_tests.run_test_stage("unit", tmp_path / "stage", [42], None, 23000)
    assert record["test_exit_code"] == 5
    assert not record["accepted"]


@pytest.mark.unit
def test_coverage_failure_rejects_passing_tests(tmp_path, monkeypatch):
    """Missing or invalid measurement cannot produce an accepted stage."""
    monkeypatch.setattr(run_tests.subprocess, "run", Mock(return_value=Mock(returncode=0)))
    monkeypatch.setattr(run_tests, "create_coverage_reports", Mock(return_value=1))
    monkeypatch.setattr(run_tests, "validate_junit", Mock(return_value=1))
    record = run_tests.run_test_stage("unit", tmp_path / "stage", [42], None, 23000)
    assert record["report_exit_code"] == 1
    assert not record["accepted"]


@pytest.mark.unit
@pytest.mark.parametrize("level", ["unit", "integration", "python"])
@pytest.mark.parametrize(
    "junit_content, expected_count",
    [
        (None, None),
        ("<invalid", None),
        ('<testsuites><testsuite tests="0"/></testsuites>', None),
        ('<testsuite tests="2" skipped="2"/>', None),
        ('<testsuite tests="1" failures="1"/>', None),
        ('<testsuite tests="1" errors="1"/>', None),
        ('<testsuite tests="invalid"/>', None),
        ('<testsuite tests="2" skipped="1"/>', 1),
    ],
)
def test_pytest_stage_requires_executed_junit_cases(
    tmp_path, monkeypatch, level, junit_content, expected_count
):
    """A zero process status requires readable, passing, nonempty JUnit evidence."""
    stage_path = tmp_path / "stage"

    def complete_pytest(*args, **kwargs):
        if junit_content is not None:
            (stage_path / "junit.xml").write_text(junit_content, encoding="utf-8")
        return subprocess.CompletedProcess(args[0], 0)

    monkeypatch.setattr(run_tests.subprocess, "run", complete_pytest)
    monkeypatch.setattr(run_tests, "create_coverage_reports", Mock(return_value=0))
    record = run_tests.run_test_stage(level, stage_path, [42], None, 23000)
    assert record["test_exit_code"] == 0
    assert record["accepted"] is (expected_count is not None)
    assert record["junit_valid"] is (expected_count is not None)
    if expected_count is None:
        assert record["junit_error"]
    else:
        assert record["executed_tests"] == expected_count
    assert json.loads((stage_path / "summary.json").read_text()) == record


@pytest.mark.integration
def test_collect_only_is_rejected_by_real_runner(tmp_path):
    """Pytest collection succeeds, but cannot satisfy the runner acceptance gate."""
    output_path = tmp_path / "collection_only"
    environment = os.environ.copy()
    environment["PYTEST_ADDOPTS"] = "--collect-only"
    environment["PYTHONIOENCODING"] = "utf-8"
    result = subprocess.run(
        [
            sys.executable, str(run_tests.ROOT / "tools/run_tests.py"),
            "--level", "unit", "--output", str(output_path),
        ],
        cwd=run_tests.ROOT, env=environment,
        capture_output=True, encoding="utf-8", timeout=120,
    )
    assert result.returncode == 1, result.stdout + result.stderr
    summary = json.loads((output_path / "summary.json").read_text())
    stage = summary["stages"][0]
    assert summary["accepted"] is False
    assert stage["test_exit_code"] == 0
    assert stage["report_exit_code"] == 0
    assert stage["junit_valid"] is False
    assert "no failures/errors" in stage["junit_error"]


@pytest.mark.unit
def test_missing_frontend_runtime_is_a_failure(tmp_path, monkeypatch):
    """An unavailable external runtime is reported as failure, not a skipped pass."""
    monkeypatch.setattr(
        run_tests.subprocess, "run", Mock(side_effect=FileNotFoundError("node missing"))
    )
    record = run_tests.run_test_stage("frontend", tmp_path / "stage", [42], None, 23000)
    assert not record["accepted"]
    assert record["python_coverage"] is False
    assert record["error"] == "node missing"


@pytest.mark.unit
def test_existing_evidence_directory_is_rejected(tmp_path, monkeypatch):
    """A reused output destination fails before launching or altering its contents."""
    evidence_file = tmp_path / "historical.json"
    evidence_file.write_text("{}")
    monkeypatch.setattr(
        sys, "argv", ["run_tests.py", "--level", "unit", "--output", str(tmp_path)]
    )
    run_stage = Mock()
    monkeypatch.setattr(run_tests, "run_test_stage", run_stage)
    with pytest.raises(SystemExit) as exit_result:
        run_tests.main()
    assert exit_result.value.code == 2
    run_stage.assert_not_called()
    assert evidence_file.read_text() == "{}"


@pytest.mark.unit
@pytest.mark.parametrize("failed_stage", ["integration", "combined-report"])
def test_all_preserves_stage_or_combined_report_failure(tmp_path, monkeypatch, failed_stage):
    """All requested stages run, but any test or aggregate report error rejects the run."""
    output_path = tmp_path / "new-evidence"
    monkeypatch.setattr(
        sys, "argv", ["run_tests.py", "--level", "all", "--output", str(output_path)]
    )
    stage_results = [
        {"level": level, "accepted": level != failed_stage}
        for level in ("unit", "integration", "system-mock")
    ]
    run_stage = Mock(side_effect=stage_results)
    monkeypatch.setattr(run_tests, "run_test_stage", run_stage)
    monkeypatch.setattr(
        run_tests, "create_coverage_reports",
        Mock(return_value=1 if failed_stage == "combined-report" else 0),
    )

    assert run_tests.main() == 1
    assert run_stage.call_count == 3
    summary = json.loads((output_path / "summary.json").read_text())
    assert not summary["accepted"]


@pytest.mark.integration
def test_scenario_child_produces_application_coverage(tmp_path):
    """The real scenario subprocess must contribute executed main/adapter lines."""
    output_path = tmp_path / "measured_suite"
    result = subprocess.run(
        [
            sys.executable, str(run_tests.ROOT / "tools/run_tests.py"),
            "--level", "system-mock", "--scenarios", "tc01_single",
            "--output", str(output_path),
        ],
        cwd=run_tests.ROOT, capture_output=True, encoding="utf-8", timeout=120,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    stage_path = output_path / "system-mock"
    coverage_data = json.loads((stage_path / "coverage.json").read_text())
    assert coverage_data["meta"]["branch_coverage"] is True
    covered_files = {name.replace("\\", "/"): data for name, data in coverage_data["files"].items()}
    for filename in ("main.py", "adapters/mock_adapter.py"):
        assert covered_files[filename]["summary"]["covered_lines"] > 0
    assert covered_files["adapters/coppeliasim_adapter.py"]["missing_lines"]
    assert not any(name.startswith("tests/") for name in covered_files)
    assert (stage_path / "html/index.html").is_file()
    assert json.loads((output_path / "summary.json").read_text())["accepted"] is True
