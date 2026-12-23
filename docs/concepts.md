# What Arete MCP does

Arete MCP is a command-line tool for checking and sharing MCP configuration.
Write one project configuration, then preview how it will appear in each
supported client. The client, not Arete MCP, calls tools during a normal session.

## Try one server in two clients

This macOS/Linux example exports a harmless local tool to temporary user
profiles. It does not need credentials to validate or export the configuration.
Start in a **new demo directory** in a terminal, not in an existing project.

1. Create and activate a Python virtual environment, then install the verified release:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install arete-mcp==1.0.3
command -v python
```

   Copy [server.py](https://github.com/AreteDriver/mcp-manager/blob/main/examples/two-clients/server.py)
   into the demo directory.
2. Save the following as `.mcp-manager.yml`. Replace the two example paths
   with your activated environment's Python executable and the copied script.
   Keep the paths quoted, especially if they contain spaces.

```yaml
project: two-client-demo
servers:
  demo:
    command: "/absolute/path/to/venv/bin/python"
    args: ["/absolute/path/to/server.py"]
```

3. Make an isolated home. Run the preview commands through the wrapper, not
   through a plain `arete-mcp project export` invocation:

```sh
demo_home="$(mktemp -d)" || exit 1
[ -d "$demo_home" ] || exit 1
printf 'Temporary profiles: %s\n' "$demo_home"
demo_cli() {
  HOME="$demo_home" CODEX_HOME="$demo_home/.codex" \
    XDG_CONFIG_HOME="$demo_home/.config" arete-mcp "$@"
}
demo_cli project validate
demo_cli project export --ide codex --dry-run
demo_cli project export --ide claude-code --dry-run
```

Expect a valid configuration and two preview destinations:
`$demo_home/.codex/config.toml` and `$demo_home/.claude.json`.
**Stop if either path points outside the printed temporary directory.**
After verifying both paths, write the example configs:

```sh
demo_cli project export --ide codex --create
demo_cli project export --ide claude-code --create
```

The exports do not put a tool in an already-running client session. To check
tool execution, start the clients separately with those same temporary
profiles and call `demo_status` in each. Expect `MCP demo OK`.
An ordinary interactive session may require its own model or sign-in; the
project's verification used Codex's direct tool call and a loopback model
stub for Claude Code. Neither test used a live model or your real settings.

For a reproducible Linux check of Codex discovery and invocation, see the
[installed-client verification walkthrough](installed-client-verification.md).

## Concept map

The [architecture diagram](https://github.com/AreteDriver/mcp-manager#architecture)
shows the CLI's data flow. This map describes the objects involved.

```mermaid
flowchart TB
    Project["Project YAML"] -->|declares| Entry["McpServer configuration"]
    Entry -->|selects| Transport["stdio, HTTP or SSE"]
    Entry -->|rendered by| Adapter["Client adapter"]
    Adapter -->|produces| Config["Client configuration"]
    Client["MCP client"] -->|reads| Config
    Client -->|connects to| Server["MCP server process or endpoint"]
    Server -->|exposes| Tool["Callable tool"]
```

A configuration describes a server. It is not a running server. The client
uses that description to start a local process or connect to an endpoint;
the server exposes the tools the client can call.
