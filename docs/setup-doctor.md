# Setup Doctor

Use a development build from this branch. Run these commands in the project root.

```sh
arete-mcp doctor .
arete-mcp doctor . --target codex --fixture --json
```

The first command reads only project configuration and checks local dependencies. The second also launches a bundled stdio server for an independent MCP handshake. **The project and fixture have separate results.** Even a successful client call leaves the project at most `validated`.

## Fix a broken entry

In a scratch directory, try either example. Keep existing files intact. This intentionally broken Claude Code example belongs in `.mcp.json`.

```json
{"mcpServers":{"demo":{"command":"missing-python","args":["-V"]}}}
```

Run `arete-mcp doctor . -t claude-code`. Look for `executable` on entry 1. Replace `missing-python` with the absolute path to an installed Python interpreter and rerun. On a machine with Python 3 on PATH, the equivalent healthy static example in `.codex/config.toml` is

```toml
[mcp_servers.demo]
command = "python3"
args = ["-V"]
```

These examples deliberately print a version and exit if manually launched. They demonstrate why static success alone cannot prove an MCP connection. For real server configuration see the [two-client walkthrough](concepts.md).

The `format` reason remains stable for automation, but its remediation now
separates UTF-8 decoding, JSON/TOML syntax, native server table shape, and
entry validation. The hint is fixed text; it never includes parser exceptions,
configuration values, server names or credentials. An entry number is provided
only when that check can identify an entry. No static success proves discovery
or invocation by an installed client.

Treat rendered configuration previews separately from the Doctor report.
A preview may contain sensitive settings; review it locally and redact it before sharing.

An entry number counts from 1 in file order. For `environment`, inspect that entry's Codex `env_vars`, bearer and header variable names or required `${NAME}` references. Set missing variables in the invoking shell and retry. For `dependency`, check the first Python script argument and absolute file arguments. Relative executables use the project root or declared working directory. Executable lookup uses the server's PATH override when present, otherwise the invoking shell's PATH. Relative search directories use the server working directory. The checks treat absolute arguments as files and cannot resolve package-manager dependencies, client policy, variable defaults or remote availability.

## Verify a client

Supply an absolute executable you trust. Change these example paths to match your installation.

```sh
arete-mcp doctor . -t codex --client-bin /opt/bin/codex
arete-mcp doctor . -t claude-code --client-bin /opt/bin/claude
```

Each command includes the independent probe. If discovery passes but invocation fails, check the installed version, local permissions and the last successful check. A restricted environment may block Claude Code's loopback listener. Use the same command on a machine permitting local connections.

## Report version 1

`--json` returns one object with integer `schema_version`, integer `exit_code` and an ordered `results` array. Each row contains string `target`, `scope` (project or fixture), `status`, ordered string array `passed`, nullable strings `reason` and `remediation`, and nullable integer `entry`. The last element of `passed` is the last successful check. Failures retain earlier evidence.

| State | Evidence |
| --- | --- |
| not_configured | No applicable file or no server entries |
| configured | Intermediate milestone in passed when a file is found |
| validated | Adapter parsed the entries and local checks passed |
| protocol_verified | Bundled fixture initialized, negotiated MCP 2024-11-05 and advertised check. Client skipped |
| client_verified | The selected client returned the receipt generated during a fresh check call |
| failed | A check failed, including protocol errors, receipt mismatch or timeout |
| unverified | Platform, permission or executable prevented verification |

Exit 1 takes priority for a failed check. Exit 3 means a requested check was unavailable or no selected project configuration validated. One missing optional client does not invalidate another healthy project. Exit 0 means all requested checks succeeded for the configured selection. CLI usage errors exit 2. Inspect the fixture status to require actual client verification.

## Execution boundary

Positional project mode ignores global profiles and rejects symlinked configuration files, symlinked .codex directories and files above 1 MiB. Reports omit user paths, server names, raw parser messages, child output and values. No project command, URL or credential enters the probe. Bare `doctor`, `doctor --project` and `doctor --protocol SERVER` retain their previous contracts. The last can contact or launch a configured server.

Active checks require POSIX. They use a temporary working directory and home, a minimal environment, a 15-second deadline per phase and process-group cleanup. Python runs the packaged fixture with isolated imports. Only supply trusted clients. An isolated profile is not an OS network sandbox and cannot prevent arbitrary behavior by an executable, system policy or detached descendants. No external model, credential, installation or global profile edit is required.

## Real-client record

Local macOS arm64, Python 3.12.13, 2026-12-18. Each client ran separately against a disposable profile. The fixture creates a fresh random receipt on the first tool call. Doctor compares the returned content with the private temporary receipt file.

| Installed client | Observed client path through the protocol | Result |
| --- | --- | --- |
| Codex CLI 0.178.0-alpha.5 | Local app-server, ephemeral thread, experimental mcpServer/tool/call | check receipt matched |
| Claude Code 2.1.169 | Strict MCP config, built-ins disabled, loopback responder supplied a scripted tool request, Claude returned the matching tool_result | check receipt matched |

The responder substitutes for model selection only. The actual Claude executable loads and calls the tool. These observations cover the listed versions and fixture only. Reproduce from a development checkout with trusted paths in `DOCTOR_CODEX` and `DOCTOR_CLAUDE` using `pytest tests/test_setup_doctor.py -k installed_client`. Each absent path skips its live test.

The [Codex JSON report](doctor-codex.json) and [Claude Code JSON report](doctor-claude-code.json) were captured through the installed console script. Each scratch project had a single demo entry with command `/usr/bin/true`. Only the isolated fixture ran. The integration tests separately exercise an empty project and expect exit 3 even when the tool succeeds.
