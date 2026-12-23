# Arete MCP Roadmap

**Latest verified release:** [v1.0.3](https://github.com/AreteDriver/mcp-manager/releases/tag/v1.0.3).

Arete MCP follows a deliberately narrow contract: discover, translate,
diagnose, validate, and safely synchronize MCP configuration. It does not host
MCP servers or assume authority over a client's runtime policy.

## Implemented milestones

| Version | Outcome |
|---------|---------|
| v0.2 | Project-scoped configuration and cross-client write-back |
| v0.3 | Deep health checks, lockfiles, monitor, and CI validation |
| v0.4 | Curated server marketplace |
| v0.5 | Config inheritance, tags, templates, and onboarding |
| v0.6 | Remote registry synchronization |
| v0.7 | Credential profiles and trusted release automation |
| v0.8 | OAuth2 device flow and permission-prompt audit tools |
| v0.9 | Native client adapters, capabilities, and static diagnostics |
| v0.10 | MCP 2026-07-28 discovery, SDK 2.x, and legacy fallback |
| v1.0.1–v1.0.3 | Stable v1 CLI and release gates; project initialization fixes; no-op sync preserves the existing backup |

## Next verification work

- Expand installed-client coverage beyond the verified Codex and Claude Code smoke checks.
- Keep dry-run, write-back, and rollback evidence tied to the exact build tested.
- Use the [production-readiness checklist](docs/production-readiness.md) for any new release candidate.

## Post-v1 policy

Patch releases are limited to bug fixes, client compatibility updates, and
security work. New targets or configuration semantics require a minor release,
documented capability changes, golden fixtures, and migration guidance.

Claude Code's private project-local state inside `~/.claude.json` remains
client-owned and intentionally outside v1. The supported shared project format
is `.mcp.json`; user-scoped state remains supported separately.

*Last updated: 2026-12-18*
