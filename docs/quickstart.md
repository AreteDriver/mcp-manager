# Quickstart

Get arete-mcp running in under 2 minutes.

---

## 1. Install

Install the current PyPI release in a virtual environment:

```bash
python -m pip install arete-mcp
mcp-manager --version
```

The examples below use the v1 command, `arete-mcp`. On 0.9.0, use
`mcp-manager` instead. For the v1 candidate, install from the root of a candidate
checkout in a separate virtual environment:

```bash
python -m pip install .
arete-mcp --version
```

### Upgrade from 0.9.0

After v1.0.1 is published, run the upgrade in the same environment used for
0.9.0. The upgrade itself does not migrate project or client config files.
Back up important client configs before applying any subsequent changes.

```bash
python -m pip install --upgrade 'arete-mcp==1.0.1'
arete-mcp --version
mcp-manager --version  # Compatibility alias
```

---

## 2. Discover Your Servers

See every MCP server configured across all your IDEs:

```bash
arete-mcp list
```

Example output:

```text
 Name        Transport   Source         Tags           Target
 ─────────────────────────────────────────────────────────────
 filesystem  stdio       claude-code    core, fs       npx -y @modelcontextprotocol/server-filesystem
 postgres    stdio       project        backend, db    npx -y @modelcontextprotocol/server-postgres
 slack       http        cursor         communication  https://mcp.slack.com/mcp
```

---

## 3. Check Health

Make sure they actually work:

```bash
arete-mcp health --deep
```

This spawns each stdio server, runs the MCP handshake, calls `tools/list`, and validates dependencies are on PATH.

Static target diagnostics are faster and do not start servers:

```bash
arete-mcp targets
arete-mcp doctor --project .
```

`doctor` validates native JSON/TOML syntax, executable and argument paths,
working directories, and the presence of referenced environment variables. It
never prints credential values.

---

## 4. Scaffold a Project Config

For a new project, use the onboarding wizard:

```bash
cd my-project
arete-mcp init
```

This will:

1. Detect your installed IDE
2. Offer to import existing servers
3. Create `.mcp-manager.yml` with a template
4. Leave `.mcp-manager.yml` and `.mcp-manager.lock` ready to commit for team sharing

Or skip the wizard and use a template directly:

```bash
arete-mcp template use python
```

---

## 5. Configure Your IDE

To export the current project's `.mcp-manager.yml`, review the file and preview
its destination first. After reviewing both, run the commented command if you
want to apply it. `--create` permits the first write when the destination does
not exist:

```bash
arete-mcp project validate
arete-mcp project export --ide cursor --dry-run
# arete-mcp project export --ide cursor --create
```

To sync servers discovered in existing client configurations instead, preview the
sync first:

```bash
arete-mcp sync --ide cursor --dry-run
```

Apply only after reviewing the preview:

```bash
# arete-mcp sync --ide cursor
```

Your Cursor config (`~/.cursor/mcp.json`) is updated atomically with a backup created first.

Codex is a native TOML target:

```bash
arete-mcp sync --ide codex --dry-run
arete-mcp sync --ide codex
```

To write a shared client-native project config, select project scope explicitly:

```bash
arete-mcp sync --ide cursor --scope project --project . --create
```

---

## 6. Validate in CI

Add this to `.github/workflows/mcp-validate.yml`:

```yaml
name: MCP Validate
on: [push, pull_request]
jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install arete-mcp
      - run: mcp-manager validate --strict
```

Catches missing env vars, broken commands, and failing servers before merge.

---

## Next Steps

- Read the [Configuration Reference](configuration.md)
- Learn about [Team Features](team.md)
- Check [IDE Support](ide-support.md) for per-IDE specifics
