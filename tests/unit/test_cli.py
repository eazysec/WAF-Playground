from typer.testing import CliRunner
from cli.main import app
import pytest

runner = CliRunner()


def test_help_exit_0():
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0


def test_start_exit_1():
    result = runner.invoke(app, ["start"])
    assert result.exit_code == 1


def test_stop_exit_1():
    result = runner.invoke(app, ["stop"])
    assert result.exit_code == 1


def test_unknown_command_exit_nonzero():
    result = runner.invoke(app, ["unknown-command"])
    assert result.exit_code != 0


def test_restore_requires_path():
    result = runner.invoke(app, ["restore"])
    assert result.exit_code != 0


def test_help_contains_commands():
    result = runner.invoke(app, ["--help"])
    assert "start" in result.output
    assert "stop" in result.output
    assert "backup" in result.output
    assert "restore" in result.output
    assert "status" in result.output
