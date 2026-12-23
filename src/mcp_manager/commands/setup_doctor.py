"""Project-only diagnostics with independent fixture evidence."""

import asyncio
import json
import os
import re
import shutil
import tomllib
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlsplit

import typer

from mcp_manager.adapters import TargetAdapter, build_target_adapters
from mcp_manager.config import IDE_CONFIG_PATHS
from mcp_manager.doctor_probe import probe
from mcp_manager.models import McpServer

CLIENTS = ("codex", "claude-code")
FIX = {
    "missing": "Add a server to .codex/config.toml (Codex) or .mcp.json (Claude Code).",
    "format": "Check syntax, server table and command, args, env or URL types.",
    "read": "Use a readable regular config file up to 1 MiB.",
    "cwd": "Correct the server working directory.",
    "executable": "Correct the executable path or PATH and check execute permission.",
    "dependency": "Check the Python script or absolute argument path.",
    "environment": "Set required environment references for this entry and rerun.",
    "unsupported": "Use a supported client on POSIX.",
    "permission": "Allow local subprocesses and, for Claude Code, loopback binding.",
    "client_unavailable": "Supply an executable absolute path to a trusted installed client.",
    "client_skipped": "To test a real client add --target CLIENT --client-bin /absolute/path.",
    "initialize": "Check the installation of Python and the bundled fixture.",
    "negotiate": "Check fixture compatibility with MCP 2024-11-05.",
    "discover": "Check that the bundled fixture advertises check.",
    "client_start": "Check client version and isolated profile support.",
    "invoke": "Check client tool permissions and fixture compatibility.",
    "timeout": "Check for stalled startup or tool execution and retry.",
}


Status = Literal[
    "not_configured", "validated", "protocol_verified", "client_verified", "failed", "unverified"
]


@dataclass
class Result:
    target: str
    scope: Literal["project", "fixture"]
    status: Status = "unverified"
    passed: list[str] = field(default_factory=list)
    reason: str | None = None
    remediation: str | None = None
    entry: int | None = None

    def stop(
        self, reason: str, status: Status = "failed", *, remediation: str | None = None
    ) -> "Result":
        self.status = status
        self.reason = reason
        self.remediation = remediation or FIX[reason]
        return self


def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate configuration key")
    return result


def check_server(server: McpServer, root: Path, raw: dict[str, Any]) -> str | None:
    refs = re.findall(r"\$\{([A-Za-z_][A-Za-z_0-9]*)\}", json.dumps(raw))
    if stdio := server.stdio_config:
        cwd = root / (stdio.cwd or ".")
        if not cwd.is_dir():
            return "cwd"
        command = stdio.command
        if "/" in command or "\\" in command:
            command = str(cwd / command)
        search = stdio.env.get("PATH", os.environ.get("PATH", os.defpath))
        # Child PATH entries are relative to the server's working directory.
        lookup = os.pathsep.join(str(cwd / part) for part in search.split(os.pathsep))
        if not shutil.which(command, path=lookup):
            return "executable"
        if re.fullmatch(r"python(?:[0-9.]+)?(?:\.exe)?", Path(command).name.lower()) and stdio.args:
            script = stdio.args[0]
            if not script.startswith("-") and not (cwd / script).exists():
                return "dependency"
        if any(Path(a).is_absolute() and not Path(a).exists() for a in stdio.args):
            return "dependency"
        refs.extend(v for v in stdio.env_vars if isinstance(v, str))
    if network := server.network_config:
        url = urlsplit(network.url)
        if (
            url.scheme not in {"http", "https"}
            or not url.hostname
            or url.port == 0
            or any(c.isspace() for c in network.url)
        ):
            return "format"
        refs.extend(network.env_headers.values())
        if network.bearer_token_env_var:
            refs.append(network.bearer_token_env_var)
    if any(not os.environ.get(key) for key in refs):
        return "environment"
    return None


def inspect_project(adapter: TargetAdapter, root: Path) -> Result:
    row = Result(adapter.name, "project")
    path = adapter.resolve_path(scope="project", project_dir=root)
    format_hint = FIX["format"]
    try:
        if path.parent.is_symlink() or path.is_symlink():
            return row.stop("read")
        if not path.exists():
            return row.stop("missing", "not_configured")
        if not path.is_file():
            return row.stop("read")
        row.passed.append("configured")
        with path.open("rb") as stream:
            data = stream.read(1048577)
        if len(data) > 1048576:
            return row.stop("read")
        format_hint = "Save the configuration as UTF-8 text."
        text = data.decode()
        if adapter.name == "codex":
            format_hint = "Check TOML syntax, including duplicate keys and tables."
            document = tomllib.loads(text)
            wrapper = "mcp_servers"
        else:
            format_hint = "Check JSON syntax, including duplicate keys."
            document = json.loads(text, object_pairs_hook=unique_object)
            wrapper = "mcpServers"
        format_hint = f"Expected a top-level object with a {wrapper} server table."
        if not isinstance(document, dict):
            return row.stop("format", remediation=format_hint)
        table = document.get(wrapper, {})
        if not isinstance(table, dict):
            return row.stop("format", remediation=format_hint)
        format_hint = "Check the server entries against the selected client's configuration schema."
        servers = adapter.parse(text, source_path=path, strict=True)
        if len(table) != len(servers):
            return row.stop("format", remediation=format_hint)
        if not servers:
            return row.stop("missing", "not_configured")
        for row.entry, server in enumerate(servers, 1):
            raw = table[server.name]
            if (
                ("command" in raw and ("url" in raw or "serverUrl" in raw))
                or ("command" in raw and raw.get("type", "stdio") != "stdio")
                or (
                    "command" not in raw
                    and raw.get("type", "http") not in ("http", "sse", "streamable-http")
                )
                or not isinstance(raw.get("command", ""), str)
                or not isinstance(raw.get("url", ""), str)
                or not isinstance(raw.get("cwd", ""), str)
                or not isinstance(raw.get("args", []), list)
                or not all(isinstance(a, str) for a in raw.get("args", []))
                or not isinstance(raw.get("env", {}), dict)
                or not all(isinstance(v, str) for v in raw.get("env", {}).values())
                or not isinstance(raw.get("env_vars", []), list)
                or not all(isinstance(v, str) and v for v in raw.get("env_vars", []))
            ):
                return row.stop(
                    "format",
                    remediation="Check this entry for transport conflicts or invalid field types.",
                )
        row.passed.append("structure")
        for row.entry, server in enumerate(servers, 1):
            format_hint = "Check this entry's HTTP or HTTPS URL, including host and port syntax."
            reason = check_server(server, root, table[server.name])
            if reason:
                return row.stop(reason, remediation=format_hint if reason == "format" else None)
            row.passed.append(f"entry_{row.entry}_dependencies")
        row.entry = None
        row.status = "validated"
        return row
    except OSError:
        return row.stop("read")
    except Exception:
        # Parser diagnostics may contain source lines, credentials or paths.
        return row.stop("format", remediation=format_hint)


def setup(root: Path, target: str | None, active: bool, binary: Path | None, machine: bool) -> None:
    if (
        not root.is_dir()
        or (target is not None and target not in CLIENTS)
        or (binary and not target)
    ):
        raise typer.BadParameter(
            "Use a project directory and select codex or claude-code for --client-bin."
        )
    adapters = build_target_adapters(IDE_CONFIG_PATHS)
    rows = []
    for name in CLIENTS if target is None else (target,):
        rows.append(inspect_project(adapters[name], root.resolve()))
        if active or binary:
            fixture = Result(name, "fixture")
            reason = asyncio.run(probe(name, binary, fixture.passed))
            if reason is None:
                fixture.status = "client_verified"
            elif reason == "client_skipped":
                fixture.stop(reason, "protocol_verified")
            elif reason in ("unsupported", "permission", "client_unavailable"):
                fixture.stop(reason, "unverified")
            else:
                fixture.stop(reason)
            rows.append(fixture)
    statuses = {row.status for row in rows}
    code = 0
    if "failed" in statuses:
        code = 1
    elif "unverified" in statuses or "validated" not in statuses:
        code = 3
    if machine:
        typer.echo(
            json.dumps(dict(schema_version=1, results=[asdict(r) for r in rows], exit_code=code))
        )
    else:
        for r in rows:
            typer.echo(
                f"{r.target} {r.scope}  {r.status}  | passed: {', '.join(r.passed) or 'none'}"
            )
            if r.reason:
                entry = f" (entry {r.entry})" if r.entry else ""
                typer.echo(f"  {r.reason}{entry} — {r.remediation}")
        retry = "arete-mcp doctor ."
        if target:
            retry += f" --target {target}"
        if binary:
            retry += " --client-bin /absolute/path"
        elif active:
            retry += " --fixture"
        typer.echo(f"Project servers were not run. Retry from project root with {retry}")
    raise typer.Exit(code)
