import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

from mcp_manager import doctor_fixture
from mcp_manager import doctor_probe as probe
from mcp_manager.cli import app


def run(root, *args, code=0):
    result_cli = CliRunner().invoke(app, ["doctor", str(root), "--json", *args])
    assert "PRIVATE" not in result_cli.output
    assert result_cli.exit_code == code, result_cli.output
    report = json.loads(result_cli.stdout)
    assert report["schema_version"] == 1 and report["exit_code"] == code
    return report["results"]


def installed_run(root, *args, code=0):
    result = subprocess.run(
        [sys.executable, "-m", "mcp_manager", "doctor", str(root), "--json", *args],
        env={**os.environ, "PYTHONPATH": str(Path(probe.__file__).resolve().parents[1])},
        capture_output=True,
        text=True,
        timeout=35,
    )
    assert "PRIVATE" not in result.stdout + result.stderr
    assert result.returncode == code, result
    report = json.loads(result.stdout)
    assert report["schema_version"] == 1 and report["exit_code"] == code
    return report["results"]


def test_absent(tmp_path):
    assert [r["status"] for r in run(tmp_path, code=3)] == ["not_configured"] * 2


@pytest.mark.parametrize(
    ("text", "failure"),
    [
        ('{"PRIVATE":', "format"),
        ('{"mcpServers":{"a":{"type":"http","command":"python3"}}}', "format"),
        ('{"mcpServers":{"a":{"type":"http","url":"https://example.invalid:bad"}}}', "format"),
        ('{"mcpServers":{"a":{"command":"PRIVATE","command":"python3"}}}', "format"),
        ('{"mcpServers":{"PRIVATE":3}}', "format"),
        ('{"mcpServers":{"PRIVATE":{"command":"does-not-exist-PRIVATE"}}}', "executable"),
        (
            '{"mcpServers":{"PRIVATE":{"command":"python3","env":{"X":"${PRIVATE_UNSET}"}}}}',
            "environment",
        ),
        ('{"mcpServers":{"PRIVATE":{"type":"http","url":"PRIVATE"}}}', "format"),
    ],
)
def test_redaction(tmp_path, text, failure):
    (tmp_path / ".mcp.json").write_text(text.replace('"python3"', json.dumps(sys.executable)))
    row = run(tmp_path, "-t", "claude-code", code=1)[0]
    assert row["reason"] == failure and row["passed"][0] == "configured"
    assert row["remediation"]


@pytest.mark.parametrize(
    ("target", "raw", "hint"),
    [
        ("claude-code", b'{"PRIVATE":', "JSON syntax"),
        ("claude-code", b'{"PRIVATE": 1, "PRIVATE": 2}', "JSON syntax"),
        ("claude-code", b'["PRIVATE"]', "mcpServers server table"),
        ("claude-code", b'{"mcpServers": "PRIVATE"}', "mcpServers server table"),
        ("claude-code", b'{"mcpServers": {"PRIVATE": 3}}', "configuration schema"),
        ("codex", b"[mcp_servers.PRIVATE", "TOML syntax"),
        ("codex", b'mcp_servers = "PRIVATE"', "mcp_servers server table"),
        ("claude-code", b"\xffPRIVATE", "UTF-8"),
    ],
)
def test_static_format_diagnostics(tmp_path, target, raw, hint):
    path = tmp_path / (".codex/config.toml" if target == "codex" else ".mcp.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    row = run(tmp_path, "-t", target, code=1)[0]
    assert row["reason"] == "format"
    assert hint in row["remediation"]
    assert path.read_bytes() == raw
    assert run(tmp_path, "-t", target, code=1)[0] == row
    human = CliRunner().invoke(app, ["doctor", str(tmp_path), "-t", target])
    assert human.exit_code == 1
    assert hint in human.output and "PRIVATE" not in human.output


@pytest.mark.skipif(os.name != "posix", reason="process groups")
def test_separate_evidence(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    directory = tmp_path / ".codex"
    directory.mkdir()
    marker = tmp_path / "PRIVATE"
    (directory / "config.toml").write_text(
        f'[mcp_servers.PRIVATE]\ncommand="/usr/bin/touch"\nargs=["{marker.name}"]'
    )
    args = ("-t", "codex")
    assert [r["status"] for r in run(tmp_path, *args)] == ["validated"]
    rows = run(tmp_path, *args, "--fixture")
    assert [r["status"] for r in rows] == ["validated", "protocol_verified"]
    assert rows[1]["passed"] == ["initialize", "negotiate", "discover"]
    assert not marker.exists()
    assert (
        run(tmp_path, *args, "--client-bin", "/missing/PRIVATE", code=3)[1]["status"]
        == "unverified"
    )


@pytest.mark.skipif(os.name != "posix", reason="process groups")
@pytest.mark.parametrize(("stage", "count"), [("initialize", 0), ("negotiate", 1), ("discover", 2)])
async def test_protocol_failures(tmp_path, monkeypatch, stage, count):
    script = tmp_path / "server.py"
    source = probe.FIXTURE.read_text()
    source = source.replace(
        *{
            "initialize": ("import json", "raise ValueError('PRIVATE')"),
            "negotiate": ('params["protocolVersion"]', '"bad"'),
            "discover": ('"name": "check"', '"name": "other"'),
        }[stage]
    )
    script.write_text(source)
    monkeypatch.setattr(probe, "FIXTURE", script)
    passed = []
    assert await probe.probe("codex", None, passed) == stage
    assert len(passed) == count


@pytest.mark.skipif(os.name != "posix", reason="process groups")
async def test_timeout_reaps(tmp_path, monkeypatch):
    pid = tmp_path / "pid"
    script = tmp_path / "server.py"
    script.write_text(
        f'import time,os\nopen({str(pid)!r},"w").write(str(os.getpid()))\ntime.sleep(60)'
    )
    monkeypatch.setattr(probe, "FIXTURE", script)
    assert await probe.probe("codex", None, [], timeout=1) == "timeout"
    with pytest.raises(ProcessLookupError):
        os.kill(int(pid.read_text()), 0)


@pytest.mark.skipif(os.name != "posix", reason="process groups")
async def test_bad_receipt(tmp_path):
    binary = tmp_path / "client"
    binary.write_text("""#!/usr/bin/env python3
import json,sys
for line in sys.stdin:
    req=json.loads(line)
    if 'id' in req:
        print(json.dumps(dict(id=req['id'],result=dict(thread=dict(id='1'),
              content=[dict(text='PRIVATE')]))),flush=True)
""")
    binary.chmod(0o700)
    passed = []
    assert await probe.probe("codex", binary, passed) == "invoke"
    assert passed[-1] == "client_ready"


@pytest.mark.parametrize(
    ("target", "key"), [("codex", "DOCTOR_CODEX"), ("claude-code", "DOCTOR_CLAUDE")]
)
def test_installed_client(tmp_path, target, key):
    if not os.environ.get(key):
        pytest.skip("Requires explicit trusted client path")
    row = installed_run(tmp_path, "-t", target, "--client-bin", os.environ[key], code=3)[1]
    assert row["status"] == "client_verified" and row["passed"][-1] == "invoke"


def test_recovery(tmp_path):
    script = tmp_path / "PRIVATE.py"
    config = tmp_path / ".mcp.json"
    config.write_text(
        json.dumps({"mcpServers": {"PRIVATE": {"command": sys.executable, "args": [script.name]}}})
    )
    args = ["doctor", str(tmp_path), "-t", "claude-code"]
    runner = CliRunner()
    broken = runner.invoke(app, args)
    assert broken.exit_code == 1 and "dependency" in broken.output
    assert "PRIVATE" not in broken.output
    script.write_text("raise RuntimeError")
    healthy = runner.invoke(app, args)
    assert healthy.exit_code == 0 and "validated" in healthy.output
    assert "PRIVATE" not in healthy.output
    assert installed_run(tmp_path, "-t", "claude-code")[0]["status"] == "validated"


def test_receipt_requires_discovery(tmp_path, monkeypatch, capsys):
    import io

    receipt = tmp_path / "receipt"
    call = dict(method="tools/call", params={"name": "check"})
    requests = [
        call,
        dict(method="initialize", params={"protocolVersion": "test"}),
        dict(method="notifications/initialized"),
        call,
        dict(method="tools/list"),
        dict(method="ping"),
        call,
    ]
    monkeypatch.setattr(
        sys,
        "stdin",
        io.StringIO("".join(json.dumps(dict(id=i, **r)) + "\n" for i, r in enumerate(requests))),
    )
    doctor_fixture.serve(str(receipt))
    replies = {r["id"]: r for r in map(json.loads, capsys.readouterr().out.splitlines())}
    assert "error" in replies[0] and "error" in replies[3]
    assert replies[6]["result"]["content"][0]["text"] == receipt.read_text()


def test_codex_env(tmp_path, monkeypatch):
    directory = tmp_path / ".codex"
    directory.mkdir()
    (directory / "config.toml").write_text(
        "[mcp_servers.demo]\ncommand='" + sys.executable + "'\nenv_vars=['PRIVATE_UNSET']"
    )
    monkeypatch.delenv("PRIVATE_UNSET", raising=False)
    assert run(tmp_path, "-t", "codex", code=1)[0]["reason"] == "environment"
    monkeypatch.setenv("PRIVATE_UNSET", "PRIVATE")
    assert run(tmp_path, "-t", "codex")[0]["status"] == "validated"


@pytest.mark.parametrize("location", ["absolute", "relative", "excluded"])
def test_server_path_overrides_parent(tmp_path, monkeypatch, location):
    cwd = tmp_path / "work"
    binaries = cwd / "PRIVATE"
    binaries.mkdir(parents=True)
    command = "doctor-test.exe" if os.name == "nt" else "doctor-test"
    binary = binaries / command
    binary.write_text("never execute")
    binary.chmod(0o700)
    excluded = location == "excluded"
    monkeypatch.setenv("PATH", str(binaries if excluded else tmp_path))
    search = {"absolute": str(binaries), "relative": binaries.name, "excluded": str(tmp_path)}
    entry = {"command": command, "cwd": str(cwd), "env": {"PATH": search[location]}}
    (tmp_path / ".mcp.json").write_text(json.dumps({"mcpServers": {"local": entry}}))
    row = run(tmp_path, "-t", "claude-code", code=1 if excluded else 0)[0]
    assert row["status"] == ("failed" if excluded else "validated")
    assert row["reason"] == ("executable" if excluded else None)
