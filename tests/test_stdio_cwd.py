"""Regression tests for local stdio working directories."""

import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

from mcp_manager.cli import app
from mcp_manager.models import StdioConfig
from mcp_manager.monitor import ServerMonitor

_FIXTURE = """
import json
import sys
for line in sys.stdin:
    msg = json.loads(line)
    meth = msg["method"]
    if "id" not in msg:
        continue
    result = {}
    if meth == "initialize":
        result = {"protocolVersion":"2024-11-05","capabilities":{"tools":{}},
                  "serverInfo":{"name":"cwd-fixture","version":"1"}}
    elif meth == "tools/list":
        result = {"tools":[{"name":"marker","description":"Synthetic marker",
                              "inputSchema":{"type":"object"}}]}
    print(json.dumps({"jsonrpc":"2.0","id":msg["id"],"result":result}), flush=True)
"""


def test_strict_validate_launches_stdio_in_configured_cwd(tmp_path: Path):
    import json

    work = tmp_path / "fixture dir"
    work.mkdir()
    (work / "fixture.py").write_text(_FIXTURE)
    config = tmp_path / ".mcp-manager.yml"
    config.write_text(
        json.dumps(
            {
                "servers": {
                    "demo": {
                        "command": sys.executable,
                        "args": ["-I", "-S", "fixture.py"],
                        "cwd": str(work),
                    }
                }
            }
        )
    )
    result = CliRunner().invoke(app, ["validate", "--strict", "--path", str(config)])
    assert result.exit_code == 0, result.output
    assert "passed deep health check" in result.output


@pytest.mark.asyncio
async def test_monitor_spawn_uses_configured_cwd(tmp_path: Path):
    import asyncio

    work = tmp_path / "fixture dir"
    work.mkdir()
    (work / "marker.py").write_text("print('configured-cwd')\n")
    server = StdioConfig(command=sys.executable, args=["-I", "-S", "marker.py"], cwd=str(work))
    proc = await ServerMonitor._spawn(server)
    try:
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=4)
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.wait()
    assert proc.returncode == 0
    assert stdout.splitlines() == [b"configured-cwd"]
