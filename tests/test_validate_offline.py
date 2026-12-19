from pathlib import Path
from unittest.mock import Mock

import pytest
from typer.testing import CliRunner

from mcp_manager.cli import app

runner = CliRunner()


@pytest.fixture(autouse=True)
def no_fetch_or_start(monkeypatch):
    fetch = Mock(side_effect=AssertionError("network fetch attempted"))
    start = Mock(side_effect=AssertionError("health checker started"))
    monkeypatch.setattr("mcp_manager.project_config.httpx.get", fetch)
    monkeypatch.setattr("mcp_manager.commands.ops.HealthChecker", start)
    yield
    fetch.assert_not_called()
    start.assert_not_called()


@pytest.mark.parametrize(
    "source",
    [
        "http://example.invalid/base",
        "https://example.invalid/base",
        "github:owner/repo/base.yml@main",
    ],
)
@pytest.mark.parametrize("prefix", ["", "file://", "relative"])
def test_remote_extends_are_rejected_before_fetch(tmp_path: Path, source: str, prefix: str):
    config = tmp_path / "project.yml"
    if prefix:
        (tmp_path / "base.yml").write_text(f"extends: ['{source}']\n")
    actual = source if not prefix else ("file://base.yml" if prefix == "file://" else "base.yml")
    config.write_text(f"extends: '{actual}'\n")
    result = runner.invoke(app, ["validate", "--offline", "--path", str(config)])
    assert result.exit_code == 1
    assert "Remote extends are not allowed" in result.output


def test_offline_resolves_local_without_starting_servers(tmp_path: Path, monkeypatch):
    telemetry = Mock(side_effect=AssertionError("telemetry wrote a record"))
    monkeypatch.setattr("mcp_manager.commands.ops.track_command", telemetry)
    (tmp_path / "base.yml").write_text("servers: {tool: {url: 'http://127.0.0.1:9/mcp'}}\n")
    config = tmp_path / "project.yml"
    config.write_text("extends: base.yml\n")
    result = runner.invoke(app, ["validate", "--offline", "--path", str(config)])
    assert result.exit_code == 0
    assert "is valid" in " ".join(result.output.split())
    telemetry.assert_not_called()


@pytest.mark.parametrize(
    ("contents", "error"),
    [
        (None, "Config not found"),
        ("", "YAML mapping"),
        ("[\n", "Failed to parse YAML"),
        ("servers: []\nextends: base.yml\n", "'servers' must be a mapping"),
        ("servers: {broken: {}}\n", "missing 'command' or 'url'"),
    ],
)
def test_invalid_offline_inputs(tmp_path: Path, contents, error: str):
    config = tmp_path / "project.yml"
    if contents is not None:
        config.write_text(contents)
    result = runner.invoke(app, ["validate", "--offline", "--path", str(config)])
    assert result.exit_code == 1
    assert error in result.output


def test_offline_conflicts_with_strict_before_reading_config(tmp_path: Path):
    result = runner.invoke(app, ["validate", "--offline", "--strict", "--path", str(tmp_path)])
    assert result.exit_code == 2
    assert "cannot be combined with" in result.output
