# What Arete MCP does

Arete MCP is a command-line tool for checking and sharing MCP **configuration**.
Write one project configuration, then preview how it will appear in each
supported client. The client, not Arete MCP, calls tools during a normal session.

## Try one server in two clients

Use a disposable project and temporary client profiles. This example does not
use API keys or contact a remote MCP server. It does not change your regular
client settings.

1. Install Arete MCP in a Python virtual environment. The example uses its
   MCP SDK dependency.
2. Copy [server.py](https://github.com/AreteDriver/mcp-manager/blob/main/examples/two-clients/server.py)
   into the disposable project. Put the following in `.mcp-manager.yml`.
   Replace the two example paths with the absolute paths to your virtual
   environment's Python executable and the copied script.

```yaml
project: two-client-demo
servers:
  demo:
    command: /absolute/path/to/python
    args: [/absolute/path/to/server.py]
```

3. From the disposable project, validate the YAML and preview both exports:

```sh
arete-mcp project validate
arete-mcp project export --ide codex --dry-run
arete-mcp project export --ide claude-code --dry-run
```

Validation should report that the project is valid; each preview should print a
destination without writing it. After confirming both paths are inside your disposable client profiles, run
the same two export commands with `--create` in place of `--dry-run`. An exported file or listed
tool is not proof of a successful tool call. To check runtime behavior, call
`demo_status` in each client and look for `MCP demo OK` in both.

## Concept map

The [architecture diagram](https://github.com/AreteDriver/mcp-manager#architecture)
shows how code moves configuration through the CLI. This map shows what the
objects mean and how they relate.

```mermaid
flowchart LR
    Project["Project YAML"] -->|declares| Entry["McpServer configuration"]
    Entry -->|selects| Transport["stdio, HTTP or SSE"]
    Adapter["Client adapter"] -->|renders| Entry
    Adapter -->|writes format for| Config["Client configuration"]
    Client["MCP client"] -->|reads| Config
    Client -->|connects to| Server["MCP server process or endpoint"]
    Server -->|exposes| Tool["Callable tool"]
```

The configuration is a description, not a running server. The client uses
that description to start a local process or connect to an endpoint. Server
tools are distinct from the server configuration and from the client adapter.
