"""Bounded local probes. No project data enters the subprocess boundary."""

import asyncio
import json
import os
import signal
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import tomlkit

from mcp_manager import protocol
from mcp_manager.config import MCP_LEGACY_PROTOCOL_VERSION

FIXTURE = Path(__file__).with_name("doctor_fixture.py").absolute()


@asynccontextmanager
async def child(
    root: Path, argv: list[str], **settings: str
) -> AsyncIterator[asyncio.subprocess.Process]:
    env = {
        "HOME": str(root),
        "PATH": os.defpath,
        "TMPDIR": str(root),
        "CODEX_HOME": str(root),
        "CLAUDE_CONFIG_DIR": str(root),
        **settings,
    }
    proc = await asyncio.create_subprocess_exec(
        *argv,
        cwd=root,
        env=env,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        yield proc
    finally:
        with suppress(ProcessLookupError):
            os.killpg(proc.pid, signal.SIGKILL)
        # Drain paused pipes before waiting for the subprocess transport to close.
        async with asyncio.timeout(2):
            if proc.stdout:
                while await proc.stdout.read(65536):
                    pass
            await proc.wait()


async def exchange(
    proc: asyncio.subprocess.Process, request: bytes, expected: int, *, mcp: bool = False
) -> dict[str, Any]:
    assert proc.stdin and proc.stdout
    proc.stdin.write(request)
    await proc.stdin.drain()
    for _ in range(100):
        response = json.loads(await proc.stdout.readline())
        if type(response.get("id")) is int and response["id"] == expected:
            if mcp and response.get("jsonrpc") != "2.0":
                raise ValueError
            if "error" in response or not isinstance(response.get("result"), dict):
                raise ValueError
            return dict(response["result"])
    raise ValueError


async def independent(root: Path, argv: list[str], passed: list[str]) -> None:
    async with child(root, argv) as proc:
        info = await exchange(proc, protocol.build_initialize_request(), 1, mcp=True)
        if not info["serverInfo"]["name"] or not isinstance(info["capabilities"]["tools"], dict):
            raise ValueError
        passed.append("initialize")
        if info.get("protocolVersion") != MCP_LEGACY_PROTOCOL_VERSION:
            raise ValueError
        passed.append("negotiate")
        tools = await exchange(
            proc,
            protocol.build_initialized_notification() + protocol.build_list_tools_request(),
            3,
            mcp=True,
        )
        if not any(
            t["name"] == "check" and t["inputSchema"]["type"] == "object" for t in tools["tools"]
        ):
            raise ValueError
        passed.append("discover")


def rpc(number: int, method: str, **params: Any) -> bytes:
    return (json.dumps(dict(id=number, method=method, params=params)) + "\n").encode()


async def codex(
    root: Path, binary: str, server: dict[str, Any], receipt: Path, passed: list[str]
) -> None:
    (root / "config.toml").write_text(tomlkit.dumps({"mcp_servers": {"arete": server}}))
    async with child(root, [binary, "app-server"]) as proc:
        await exchange(
            proc,
            rpc(
                1,
                "initialize",
                clientInfo=dict(name="doctor", version="1"),
                capabilities=dict(experimentalApi=True),
            ),
            1,
        )
        data = await exchange(
            proc,
            b'{"method":"initialized"}\n'
            + rpc(2, "thread/start", ephemeral=True, approvalPolicy="never", sandbox="read-only"),
            2,
        )
        passed.append("client_ready")
        result = await exchange(
            proc,
            rpc(
                3,
                "mcpServer/tool/call",
                threadId=data["thread"]["id"],
                server="arete",
                tool="check",
                arguments={},
            ),
            3,
        )
        if (
            not receipt.is_file()
            or result.get("isError")
            or result["content"][0]["text"] != receipt.read_text()
        ):
            raise ValueError


async def probe(
    target: str, binary: Path | None, passed: list[str], timeout: float = 15
) -> str | None:
    if os.name != "posix" or target not in ("codex", "claude-code"):
        return "unsupported"
    argv = [sys.executable, "-I", "-S", str(FIXTURE)]
    try:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            async with asyncio.timeout(timeout):
                await independent(root, [*argv, str(root / "unused")], passed)
            if binary is None:
                return "client_skipped"
            if not binary.is_absolute() or not binary.is_file() or not os.access(binary, os.X_OK):
                return "client_unavailable"
            receipt = root / "receipt"
            server = {"command": argv[0], "args": [*argv[1:], str(receipt)]}
            async with asyncio.timeout(timeout):
                runner = codex if target == "codex" else claude
                await runner(root, str(binary), server, receipt, passed)
            passed.append("invoke")
            return None
    except PermissionError:
        return "permission"
    except TimeoutError:
        return "timeout"
    except Exception:
        return ["initialize", "negotiate", "discover", "client_start", "invoke"][len(passed)]


async def claude(
    root: Path, binary: str, server: dict[str, Any], receipt: Path, passed: list[str]
) -> None:
    config = root / "fixture.json"
    config.write_text(json.dumps({"mcpServers": {"arete": server}}))
    done = asyncio.Event()
    tool = "mcp__arete__check"

    async def respond(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            headers = (await reader.readuntil(b"\r\n\r\n")).lower()
            size = int(headers.split(b"content-length:")[1].split(b"\r")[0])
            if not 0 < size <= 2000000:
                return
            request = json.loads(await reader.readexactly(size))
            if "client_ready" in passed:
                for message in request["messages"]:
                    for block in message["content"]:
                        if (
                            isinstance(block, dict)
                            and block.get("type") == "tool_result"
                            and block.get("tool_use_id") == "toolu_doctor"
                            and not block.get("is_error")
                            and receipt.is_file()
                            and receipt.read_text() in json.dumps(block["content"])
                        ):
                            done.set()
                            return
            if not any(t["name"] == tool for t in request.get("tools", [])):
                writer.write(b"HTTP/1.1 400 Bad Request\r\nContent-Length: 0\r\n\r\n")
                return
            if "client_ready" not in passed:
                passed.append("client_ready")
            writer.write(
                b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nConnection: close\r\n\r\n"
            )
            events: list[dict[str, Any]] = [
                dict(
                    type="message_start",
                    message=dict(
                        id="msg_doctor",
                        type="message",
                        role="assistant",
                        model=request["model"],
                        content=[],
                        stop_reason=None,
                        stop_sequence=None,
                        usage=dict(input_tokens=1, output_tokens=1),
                    ),
                ),
                dict(
                    type="content_block_start",
                    index=0,
                    content_block=dict(type="tool_use", id="toolu_doctor", name=tool, input={}),
                ),
                dict(
                    type="content_block_delta",
                    index=0,
                    delta=dict(type="input_json_delta", partial_json="{}"),
                ),
                dict(type="content_block_stop", index=0),
                dict(
                    type="message_delta",
                    delta=dict(stop_reason="tool_use", stop_sequence=None),
                    usage=dict(output_tokens=1),
                ),
                dict(type="message_stop"),
            ]
            for event in events:
                writer.write(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n".encode())
            await writer.drain()
        except Exception:
            return
        finally:
            writer.close()

    async with await asyncio.start_server(respond, "127.0.0.1", 0) as listener:
        port = listener.sockets[0].getsockname()[1]
        args = [
            binary,
            "-p",
            "Run check",
            "--strict-mcp-config",
            "--mcp-config",
            str(config),
            "--tools",
            "",
            "--allowedTools",
            tool,
            "--no-session-persistence",
            "--setting-sources",
            "",
        ]
        async with child(
            root,
            args,
            ANTHROPIC_BASE_URL=f"http://127.0.0.1:{port}",
            ANTHROPIC_API_KEY="fixture",
            CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",
            ENABLE_TOOL_SEARCH="false",
        ) as proc:
            assert proc.stdin
            proc.stdin.close()
            while not done.is_set():
                if proc.returncode is not None:
                    raise ValueError
                await asyncio.sleep(0.05)
