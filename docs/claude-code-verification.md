# Verify Arete MCP with installed Claude Code on Linux

This companion to the [installed Codex walkthrough](installed-client-verification.md) verifies that an installed client can do more than read a valid config: it must return the result of a real local MCP tool.

## Prerequisites

- Linux with Bubblewrap and unprivileged network namespaces enabled. If isolation fails, stop; do not substitute a hosted request.
- Claude Code 2.1.330 for an exact client-version replay.
- Python 3.14 for the recorded setup. Use a fresh virtual environment with Arete MCP 1.0.4 and MCP SDK 2.4.0. These pins describe the test, not a recommendation to downgrade existing installs.

Download/install dependencies before the offline exercise, or use a trusted local wheelhouse if installation must also be offline:

    python3.14 -m venv .venv
    .venv/bin/python -m pip install 'arete-mcp==1.0.4' 'mcp==2.4.0'

Save [replay.sh](assets/claude-code-proof/replay.sh), [server.py](assets/claude-code-proof/server.py), and [mock.py](assets/claude-code-proof/mock.py) in the same directory. Review the files before running them: a configured stdio server executes the specified local command. Run from that directory:

    bash replay.sh "$PWD/.venv/bin/python" "$(command -v claude)"

The recorded replay used an already-installed pinned package pair, a new project, and a new Claude profile.

## What the runner checks

1. It creates a disposable home and a project containing only the sample. The sample declares one local stdio server in .mcp-manager.yml.
2. It loads the Arete MCP exporter from the supplied Python environment after checking both package versions. It runs `arete-mcp project export --ide claude-code --path PROJECT --create --dry-run` and asserts that the preview did not create the Claude config. It reruns without `--dry-run` and checks the temporary .claude.json contains exactly the expected server command and arguments.
3. It starts a loopback-only scripted model stub inside a Linux namespace with no external network. The installed Claude Code binary discovers `mcp__demo__demo_status`, invokes it through the exported stdio config, and passes back the actual tool response. The stub checks the exact “MCP demo OK” value and rejects tool errors; the model text is not used as proof. There is no real model, sign-in, or API credential.
4. It prints the receipt and disposes of the temporary home and project on exit. It does not change the normal Claude profile. The host mounts are read-only outside scratch during the export and invocation.

Expected final line:

    CLAUDE_EXIT 0 DISCOVERED 1 INVOKED_EXACT 1

If export succeeds but discovery is zero, verify the temporary HOME matches the config destination; do not point the runner at your usual profile. If discovery succeeds but invocation is zero, this is not a pass: verify the exact executable, isolated fixture, and tool result. If Bubblewrap is unavailable, record “not tested” for native invocation.

## Evidence and limits

On December 21, 2026 UTC, the initial run and a fresh-directory replay both passed with Claude Code 2.1.330, Arete MCP 1.0.4 and MCP SDK 2.4.0. Proof covers one named installed Linux client, its user-format export in a disposable profile, and one harmless stdio tool. It does not establish general MCP conformance, remote transports, authentication, production safety, model quality, or other client versions.

See [Claude Code’s MCP configuration reference](https://code.claude.com/docs/en/mcp) for current client scopes. The scoped config in this fixture is deliberately temporary; it is not a recommendation to modify a live user profile.
