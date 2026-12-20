"""Portable wire-contract checks. Only installed-client tests prove execution."""

import json
import tomllib
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from mcp_manager import doctor_probe as probe


@pytest.fixture
def transcript(monkeypatch):
    sent = []

    def configure(*responses):
        lines = [json.dumps(response).encode() + b"\n" for response in responses]

        def write(data):
            sent.extend(json.loads(line) for line in data.splitlines())

        @asynccontextmanager
        async def child(root, argv):
            yield SimpleNamespace(
                stdin=SimpleNamespace(write=write, drain=AsyncMock()),
                stdout=SimpleNamespace(readline=AsyncMock(side_effect=lines)),
            )

        monkeypatch.setattr(probe, "child", child)
        return sent

    return configure


def reply(number, result):
    return {"jsonrpc": "2.0", "id": number, "result": result}


async def test_discovery_ignores_notifications_and_unrelated_ids(tmp_path, transcript):
    info = {
        "serverInfo": {"name": "fixture"},
        "capabilities": {"tools": {}},
        "protocolVersion": probe.MCP_LEGACY_PROTOCOL_VERSION,
    }
    sent = transcript(
        {"method": "notifications/message"},
        reply(True, {}),
        reply(1, info),
        reply(2, {}),
        reply(3, {"tools": [{"name": "check", "inputSchema": {"type": "object"}}]}),
    )
    passed = []
    await probe.independent(tmp_path, [], passed)
    assert passed == ["initialize", "negotiate", "discover"]
    assert [m["method"] for m in sent] == ["initialize", "notifications/initialized", "tools/list"]


@pytest.mark.parametrize(
    "response",
    [
        {"id": 1, "result": {}},
        {"id": 1, "jsonrpc": "2.0", "error": {"code": -32601}},
        reply(1, []),
        reply(1, {"serverInfo": {"name": "fixture"}, "capabilities": {"tools": False}}),
    ],
)
async def test_malformed_initialize_cannot_advance(tmp_path, transcript, response):
    transcript(response)
    passed = []
    with pytest.raises(ValueError):
        await probe.independent(tmp_path, [], passed)
    assert not passed


@pytest.mark.parametrize(
    ("receipt", "text", "error"),
    [(None, "value", False), ("value", "other", False), ("value", "value", True)],
)
async def test_codex_rejects_unproven_result(tmp_path, transcript, receipt, text, error):
    path = tmp_path / "receipt"
    if receipt:
        path.write_text(receipt)
    sent = transcript(
        reply(1, {}),
        reply(2, {"thread": {"id": "isolated"}}),
        reply(3, {"content": [{"text": text}], "isError": error}),
    )
    passed = []
    server = {"command": "fixture", "args": ["-I"]}
    with pytest.raises(ValueError):
        await probe.codex(tmp_path, "client", server, path, passed)
    assert passed == ["client_ready"]
    config = tomllib.loads((tmp_path / "config.toml").read_text())
    assert config == {"mcp_servers": {"arete": server}}
    assert sent[2]["params"]["ephemeral"] is True
    assert sent[2]["params"]["sandbox"] == "read-only"
    assert sent[3]["method"] == "mcpServer/tool/call"
    assert sent[3]["params"] == {
        "threadId": "isolated",
        "server": "arete",
        "tool": "check",
        "arguments": {},
    }


async def test_claude_responder_requires_matching_tool_result(tmp_path, monkeypatch):
    receipt = tmp_path / "receipt"
    receipt.write_text("test-receipt")
    passed = []
    listener = Mock()
    listener.getsockname.return_value = ("127.0.0.1", 12345)
    callbacks = []

    @asynccontextmanager
    async def listen(callback, host, port):
        assert (host, port) == ("127.0.0.1", 0)
        callbacks.append(callback)
        yield SimpleNamespace(sockets=[listener])

    async def request(**payload):
        body = json.dumps(payload).encode()
        reader = SimpleNamespace(
            readuntil=AsyncMock(return_value=f"Content-Length: {len(body)}\r\n\r\n".encode()),
            readexactly=AsyncMock(return_value=body),
        )
        writer = Mock(drain=AsyncMock())
        await callbacks[0](reader, writer)
        writer.close.assert_called_once()
        return b"".join(call.args[0] for call in writer.write.call_args_list)

    @asynccontextmanager
    async def child(root, args, **settings):
        assert settings["ANTHROPIC_BASE_URL"] == "http://127.0.0.1:12345"
        assert "--strict-mcp-config" in args
        assert b"400 Bad Request" in await request(tools=[])
        assert not passed
        stream = await request(tools=[{"name": "mcp__arete__check"}], model="test")
        assert b"toolu_doctor" in stream
        assert passed == ["client_ready"]
        for identifier in ("wrong", "toolu_doctor"):
            response = await request(
                messages=[
                    {
                        "content": [
                            {
                                "type": "tool_result",
                                "tool_use_id": identifier,
                                "content": "test-receipt",
                            }
                        ]
                    }
                ]
            )
            if identifier == "wrong":
                assert b"400 Bad Request" in response
            else:
                assert response == b""
        yield SimpleNamespace(stdin=Mock(), returncode=1)

    monkeypatch.setattr(probe.asyncio, "start_server", AsyncMock(side_effect=listen))
    monkeypatch.setattr(probe, "child", child)
    await probe.claude(tmp_path, "client", {"command": "fixture"}, receipt, passed)
