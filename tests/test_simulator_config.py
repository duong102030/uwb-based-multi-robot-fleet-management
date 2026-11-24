"""Local installation selection without starting simulator or modifying user files."""

import io
import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from tools import with_sim


@pytest.fixture
def installation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Provide an executable installation with spaces and no environment override."""
    monkeypatch.delenv("COPPELIASIM_ROOT", raising=False)
    simulator_root = tmp_path / "Simulator directory"
    simulator_root.mkdir()
    executable = simulator_root / with_sim.SIMULATOR_EXECUTABLE
    executable.write_text("#!/bin/sh\nexit 0\n")
    executable.chmod(0o755)
    return simulator_root


def mock_terminal_input(monkeypatch: pytest.MonkeyPatch, input_text: str) -> None:
    """Replace stdin with controlled interactive input for the current test.

    Args:
        monkeypatch: Pytest fixture that restores stdin after the test.
        input_text: Lines to consume, with EOF after the final character.
    """
    input_stream = io.StringIO(input_text)
    monkeypatch.setattr(input_stream, "isatty", lambda: True)
    monkeypatch.setattr(with_sim.sys, "stdin", input_stream)


@pytest.mark.integration
def test_first_run_retries_and_saves_then_reuses(
    installation, tmp_path, monkeypatch, capsys
):
    """Invalid input is not saved; a valid directory is reused without stdin."""
    config_path = tmp_path / "local/config.json"
    mock_terminal_input(monkeypatch, f"\n/missing/simulator\n{installation}\n")
    assert with_sim.resolve_simulator_directory(config_path=config_path) == installation
    assert json.loads(config_path.read_text()) == {"simulator_root": str(installation)}
    assert with_sim.SIMULATOR_EXECUTABLE in capsys.readouterr().err
    monkeypatch.setattr(with_sim.sys, "stdin", io.StringIO())
    assert with_sim.resolve_simulator_directory(config_path=config_path) == installation


@pytest.mark.integration
def test_interactive_launch_accepts_executable_then_enter(installation, tmp_path, monkeypatch, capsys):
    """A shell-detected terminal accepts a quoted executable and offers it on the next launch."""
    config_path = tmp_path / "local/config.json"
    executable = installation / with_sim.SIMULATOR_EXECUTABLE
    for entry in (f'"{executable}"\n', "\n"):
        monkeypatch.setattr(with_sim.sys, "stdin", io.StringIO(entry))
        assert with_sim.resolve_simulator_directory(
            config_path=config_path, prompt_on_launch=True
        ) == installation
    assert f"Enter = {installation}" in capsys.readouterr().err
    assert json.loads(config_path.read_text())["simulator_root"] == str(installation)


@pytest.mark.integration
def test_overrides_and_reconfiguration(installation, tmp_path, monkeypatch):
    """CLI wins over environment; explicit reconfiguration replaces stale data."""
    config_path = tmp_path / "config.json"
    config_path.write_text('{"simulator_root": "/missing"}')
    monkeypatch.setenv("COPPELIASIM_ROOT", "/invalid/environment")
    selected_directory = with_sim.resolve_simulator_directory(
        str(installation), config_path=config_path
    )
    assert selected_directory == installation
    assert json.loads(config_path.read_text())["simulator_root"] == "/missing"
    monkeypatch.setenv("COPPELIASIM_ROOT", str(installation))
    assert with_sim.resolve_simulator_directory(config_path=config_path) == installation
    mock_terminal_input(monkeypatch, f"{installation}\n")
    selected_directory = with_sim.resolve_simulator_directory(
        reconfigure=True, config_path=config_path
    )
    assert selected_directory == installation
    assert json.loads(config_path.read_text())["simulator_root"] == str(installation)


@pytest.mark.unit
def test_missing_noninteractive_configuration(installation, tmp_path, monkeypatch):
    """Unconfigured automation fails rather than prompting or creating files."""
    config_path = tmp_path / "config.json"
    monkeypatch.setattr(with_sim.sys, "stdin", io.StringIO())
    with pytest.raises(ValueError, match="COPPELIASIM_ROOT"):
        with_sim.resolve_simulator_directory(config_path=config_path)
    assert not config_path.exists()


@pytest.mark.parametrize(
    "saved_data",
    ['{}', '[]', '{invalid', '{"simulator_root": "/missing"}'],
)
@pytest.mark.integration
def test_invalid_saved_configuration(installation, tmp_path, saved_data):
    """Corrupt or stale configuration is reported without silently replacing it."""
    config_path = tmp_path / "config.json"
    config_path.write_text(saved_data)
    with pytest.raises((ValueError, FileNotFoundError)):
        with_sim.resolve_simulator_directory(config_path=config_path)
    assert config_path.read_text() == saved_data


@pytest.mark.unit
def test_cancelled_prompt_and_nonexecutable(installation, tmp_path, monkeypatch):
    """EOF cancels cleanly; a nonexecutable script cannot be configured."""
    mock_terminal_input(monkeypatch, "")
    with pytest.raises(ValueError, match="cancelled"):
        with_sim.resolve_simulator_directory(config_path=tmp_path / "config.json")
    executable = installation / with_sim.SIMULATOR_EXECUTABLE
    if with_sim.os.name == "nt":
        executable.rename(installation / "wrong-name.exe")
    else:
        executable.chmod(0o644)
    with pytest.raises(FileNotFoundError):
        with_sim.validate_simulator_directory(str(installation))


@pytest.mark.parametrize("explicit_directory", ["", "   "])
@pytest.mark.unit
def test_empty_override_does_not_fall_back(
    installation, tmp_path, monkeypatch, explicit_directory
):
    """Invalid CLI input must fail even if both lower-priority sources are valid."""
    config_path = tmp_path / "config.json"
    saved_data = json.dumps({"simulator_root": str(installation)})
    config_path.write_text(saved_data)
    monkeypatch.setenv("COPPELIASIM_ROOT", str(installation))

    with pytest.raises(ValueError, match="must not be empty"):
        with_sim.resolve_simulator_directory(
            explicit_directory, config_path=config_path
        )

    assert config_path.read_text() == saved_data


@pytest.mark.unit
def test_home_directory_expansion(installation, tmp_path, monkeypatch):
    """Home notation resolves before validating an installation with spaces."""
    monkeypatch.setattr(
        with_sim.os.path, "expanduser", lambda path: str(tmp_path)
    )
    selected_directory = with_sim.validate_simulator_directory("~/Simulator directory")
    assert selected_directory == installation


@pytest.mark.unit
def test_save_failure_is_reported(installation, tmp_path, monkeypatch, capsys):
    """A failed configuration write must not be reported as successful setup."""
    config_path = tmp_path / "config.json"
    mock_terminal_input(monkeypatch, f"{installation}\n")
    write_config = Mock(side_effect=PermissionError("Configuration is read-only"))
    monkeypatch.setattr(Path, "write_text", write_config)

    with pytest.raises(PermissionError, match="read-only"):
        with_sim.resolve_simulator_directory(config_path=config_path)

    assert not config_path.exists()
    assert "Đã lưu" not in capsys.readouterr().err


@pytest.mark.integration
def test_configure_only_cli_does_not_launch(installation, monkeypatch, capsys):
    """CLI prints only the selected path and returns zero without launch side effects."""
    monkeypatch.setattr(
        with_sim.sys,
        "argv",
        ["with_sim.py", "--sim-dir", str(installation), "--configure-only"],
    )
    launch_process = Mock()
    probe_port = Mock()
    create_results = Mock()
    write_config = Mock()
    monkeypatch.setattr(with_sim.subprocess, "Popen", launch_process)
    monkeypatch.setattr(with_sim.socket, "create_connection", probe_port)
    monkeypatch.setattr(Path, "mkdir", create_results)
    monkeypatch.setattr(Path, "write_text", write_config)

    assert with_sim.main() == 0

    output = capsys.readouterr()
    assert output.out == f"{installation}\n"
    assert output.err == ""
    launch_process.assert_not_called()
    probe_port.assert_not_called()
    create_results.assert_not_called()
    write_config.assert_not_called()


@pytest.mark.integration
def test_configure_only_cli_rejects_empty_path(installation, monkeypatch, capsys):
    """CLI reports invalid explicit configuration with exit code 2 and no path output."""
    monkeypatch.setenv("COPPELIASIM_ROOT", str(installation))
    monkeypatch.setattr(
        with_sim.sys, "argv", ["with_sim.py", "--sim-dir", "", "--configure-only"]
    )

    with pytest.raises(SystemExit) as exit_result:
        with_sim.main()

    assert exit_result.value.code == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert "must not be empty" in output.err
