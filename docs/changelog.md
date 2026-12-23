# Changelog

The repository-root
[CHANGELOG.md](https://github.com/AreteDriver/mcp-manager/blob/main/CHANGELOG.md)
is the canonical release history. Keeping one source avoids version and path
drift between the package and documentation site.

## Current release

[v1.0.3](https://github.com/AreteDriver/mcp-manager/releases/tag/v1.0.3) preserves backups on no-op sync. [v1.0.2](https://github.com/AreteDriver/mcp-manager/releases/tag/v1.0.2) fixed empty server maps and custom project names in `project init`.

## Historical: v1.0.1 highlights

- Native Codex TOML discovery and write-back
- Target capabilities via `arete-mcp targets`
- Static JSON/TOML, path, and environment diagnostics via `arete-mcp doctor`
- Official project scopes for Codex, Claude Code, and Cursor
- Lossy-translation warnings and strict diagnostic parsing
- MCP 2026-07-28 protocol probing with legacy fallback
- Crash-safe config writes and fail-closed release/security gates
- Linux, macOS, and Windows CI coverage
