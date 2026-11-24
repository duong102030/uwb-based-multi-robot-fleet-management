"""Strict, non-clobbering evidence files and explicit acceptance checks."""

from datetime import datetime, timezone
from pathlib import Path
import json
import xml.etree.ElementTree as ET

from config.validation import load_json, parse_finite_float, reject_json_constant

ROOT = Path(__file__).resolve().parents[1]


def timestamp() -> str:
    """Return a UTC identifier for a new evidence destination."""

    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def default_report_path(prefix: str, suffix: str = ".json") -> Path:
    """Choose a unique default name without touching historical reports."""

    return ROOT / "results" / f"{timestamp()}_{prefix}{suffix}"


def write_json_new(path: Path, data: object) -> None:
    """Write strict JSON exclusively; raise FileExistsError instead of replacing evidence."""

    encoded = json.dumps(data, indent=2, allow_nan=False) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("x") as stream:
        stream.write(encoded)


def write_text_new(path: Path, content: str) -> None:
    """Write a new UTF-8 document without replacing an existing report."""

    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("x", encoding="utf-8") as stream:
        stream.write(content)


def load_records(path: Path) -> list[dict]:
    """Read a nonempty strict suite with successful, unique, safe records.

    Args:
        path: Existing JSON array report.

    Returns:
        List of records with accepted=True, exit_code=0, unique scenario/seed,
        and zero geometric/native collisions and reservation violations.

    Raises:
        OSError: If the report cannot be read.
        ValueError: For malformed/empty JSON, invalid case identity or rejected run.

    The expected case matrix is checked separately by require_cases.
    """

    # Suite roots are arrays; use the same strict decoder as config objects.
    records = json.loads(
        path.read_text(encoding="utf-8"),
        parse_float=parse_finite_float,
        parse_constant=reject_json_constant,
    )

    if not isinstance(records, list) or not records:
        raise ValueError(f"Suite is empty or malformed: {path}")

    cases = set()

    for record in records:
        if (
            not isinstance(record, dict)
            or record.get('accepted') is not True
            or record.get('exit_code') != 0
        ):
            raise ValueError(f"Rejected run or nonzero exit code in {path}")

        case = (record.get("scenario"), record.get("seed"))

        if not isinstance(case[0], str) or type(case[1]) is not int or case in cases:
            raise ValueError(f"Duplicate or invalid scenario/seed in {path}")

        cases.add(case)

        if any(
            record.get(field) != 0
            for field in ('collision_count', 'native_collision_count', 'reservation_violations')
        ):
            raise ValueError(f"Unsafe recorded run in {path}")

    return records


def require_backend(records: list[dict], backend: str, report_dir: Path) -> None:
    """Verify the recorded backend against each run manifest before aggregation.

    Historical suites store absolute paths from the original machine. Relocated
    evidence keeps its run directory next to the suite. Missing manifests and
    conflicting backend, scenario or seed fail validation.
    """
    for record in records:
        if record.get("backend", backend) != backend or not record.get("results"):
            raise ValueError(f"Expected {backend} run evidence")
        run_path = Path(record["results"].replace("\\", "/"))
        manifest_path = report_dir / run_path.name / "manifest.json"
        if not manifest_path.is_file():
            manifest_path = run_path / "manifest.json"
        manifest = load_json(manifest_path)
        scenario = manifest["scenario"]
        if (
            manifest["software"]["backend"] != backend
            or scenario["name"] != record["scenario"]
            or scenario["seed"] != record["seed"]
        ):
            raise ValueError(f"Run manifest does not match {backend} evidence: {manifest_path}")


def require_cases(records: list[dict], expected: set[tuple[str, int]]) -> None:
    """Reject missing, extra or duplicate expected scenario/seed evidence."""

    actual = {(record["scenario"], record["seed"]) for record in records}

    if len(actual) != len(records) or actual != expected:
        raise ValueError(
            f'Evidence case mismatch: missing={expected - actual}, extra={actual - expected}',
        )


def validate_junit(path: Path) -> int:
    """Require executed passing JUnit cases, even under Python optimization.

    Args:
        path: XML report containing testsuite elements.

    Returns:
        Executed test count, excluding skipped cases.

    Raises:
        OSError: If the XML file cannot be read.
        xml.etree.ElementTree.ParseError: If XML is malformed.
        ValueError: If no tests ran or any failure/error is reported.
    """

    suites = list(ET.parse(path).getroot().iter("testsuite"))
    executed = sum(int(suite.get("tests", 0)) - int(suite.get("skipped", 0)) for suite in suites)
    failures = sum(int(suite.get("failures", 0)) + int(suite.get("errors", 0)) for suite in suites)

    if not suites or executed <= 0 or failures:
        raise ValueError("JUnit evidence must contain executed tests with no failures/errors")

    return executed


def require_scene_checks(scene: dict) -> None:
    """Require saved bridge identity, idle behavior and watchdog evidence together."""

    required = ("accepted", "bridge_source_matches", "idle_without_controller", "watchdog_stops_stale_command")

    if any(scene.get(field) is not True for field in required):
        raise ValueError("Scene identity, idle or watchdog check did not pass")
