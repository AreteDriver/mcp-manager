# Manage project MCP configuration with Arete MCP

Arete MCP translates a project-owned `.mcp-manager.yml` into native MCP client
configurations, helps teams preview changes, and separates static validation
from client verification.

## Choose the configuration source

| Goal | Command | Input and destination |
| --- | --- | --- |
| See configured servers and where they came from | `arete-mcp list --project . --json` | Discovered client and project configs. Check each row's `source_path` for its scope. |
| Share a team configuration | `arete-mcp project export --ide codex --dry-run` | Reads `.mcp-manager.yml`. Reports the target user config path. |
| Copy discovered entries to a project Codex config | `arete-mcp sync --ide codex --scope project --project . --dry-run` | Renders discovered entries for `.codex/config.toml` in the selected project. |
| Save a portable config in the Arete registry | `arete-mcp import portable.json` | Writes the registry. Run discovery to confirm the inputs to a separate sync. |

## Validate, preview, apply

Keep `.mcp-manager.yml` in version control and credentials outside it. For a team
config, run this sequence from the project root:

```sh
arete-mcp project validate
arete-mcp project export --ide codex --dry-run
```

Review the project file and destination. In v1.1.0, the `project export`
preview reports the destination and validates rendering without displaying the
rendered settings or field-level warnings. Check the [client capability
matrix](ide-support.md#safe-translation) if the project relies on settings that
vary by client. A `sync` preview renders the resulting config and reports
translation warnings. The current source also reports the destination and scope
on stderr. With v1.1.0, use the selected scope to locate the destination
because the sync preview displays no path. In current source, the destination
and scope are written to stderr without changing the rendered preview or
existing translation warning behavior. A preview does not prove the installed
client can call a tool.

When ready, repeat the selected command without `--dry-run`. Use `--create`
when the destination is missing and you intend to create it. Before editing an
existing config, keep a known-good copy and confirm what should be preserved.
Arete keeps a `.mcp-manager-backup` sibling when it updates an existing config.

In CI, run `arete-mcp validate --path .` on the project-owned YAML. This checks
the declared configuration without launching its servers.

## Diagnose and verify

- For native project config, run `arete-mcp doctor . --target claude-code --json`
  or select `codex`. In a failed row, read `reason`, `entry` and
  `remediation`. The entry number is one-based in file order. For a generic
  `format` error, inspect that entry's fields and URL syntax. `project validate`
  applies to team YAML.
- Doctor's `validated` means the static project checks passed. To diagnose a
  trusted server that still fails, use
  `arete-mcp health --project . --server SERVER --deep --json`. This can launch
  the configured program or connect to its endpoint. Read the JSON `status`
  and `error_message` even when the process exits successfully. If a local
  stdio server fails initialization and the CLI has limited detail, inspect
  its configured executable, arguments and working directory. For a trusted
  disposable process, capture its startup stderr and exit status in the
  same working directory and environment.
- `arete-mcp doctor . --fixture` checks the bundled protocol fixture. Passing
  that check establishes fixture discovery. A check through an installed
  client with `--client-bin` verifies a call to the same bundled tool.

## Restore a known-good configuration

Stop writing to the target while diagnosing the breakage. Compare the current
file with its saved copy, and confirm that the saved copy preserves unrelated
client settings. Restore that copy, rerun Doctor for the native project target,
and verify the source path and expected server with
`arete-mcp list --project . --json`. If operational recovery is required,
follow with an active check of the trusted server.
