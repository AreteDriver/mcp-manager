# Verify an installed MCP client with one local tool

Exporting configuration is not proof that a client can call a tool. This
Linux walkthrough checks validation, a non-writing preview, configuration
load, tool discovery and an exact response from the installed client.

## 1. Prepare an isolated project

Use Linux with Python 3.11 or later (including `venv`) and the native Codex
CLI on your path. The recorded run used Codex 0.164.0. If a different version
does not expose the experimental direct-call method, record it as unverified.
Use a dedicated shell for the commands below; nothing activates or changes a
normal Codex profile. Installing the dependencies may require network access;
the tool proof needs neither sign-in nor a model call.

```sh
set -eu
CODEX_BIN="$(command -v codex)" || exit 1
case "$CODEX_BIN" in /*) ;; *) echo "Need an absolute Codex executable path"; exit 1;; esac
"$CODEX_BIN" --version
scratch="$(mktemp -d)" || exit 1
mkdir -p "$scratch/project" "$scratch/home"
cd "$scratch/project" || exit 1
python3 -m venv "$scratch/venv"
"$scratch/venv/bin/python" -m pip install 'arete-mcp==1.0.4' 'mcp==2.4.0'
```

Save the [pinned example server](https://github.com/AreteDriver/mcp-manager/blob/74c7805055e633cdd136d00fdc66da050cf97d98/examples/two-clients/server.py)
as `server.py` in the new project. Only use this reviewed demo fixture:
starting a stdio MCP server executes its configured command.

Save the following as `probe.py`:

```python
import json
import os
import selectors
import subprocess
import sys
import time
import tomllib
from pathlib import Path

root = Path.cwd()
home = Path(os.environ["CODEX_HOME"])
config = tomllib.loads((home / "config.toml").read_text())
if set(config["mcp_servers"]) != {"demo"}:
    raise SystemExit("HOLD: unexpected configured servers")

with (root / "codex.stderr").open("w") as log:
    child = subprocess.Popen(
        [sys.argv[1], "app-server", "--listen", "stdio://"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, bufsize=0,
    )
    with selectors.DefaultSelector() as ready:
        ready.register(child.stdout, selectors.EVENT_READ)
        pending = bytearray()

        def rpc(method, params=None, request_id=None):
            request = {"method": method, "params": params or {}}
            if request_id is not None:
                request["id"] = request_id
            child.stdin.write(json.dumps(request).encode() + b"\n")
            if request_id is None:
                return None
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                if b"\n" not in pending:
                    if not ready.select(max(0, deadline - time.monotonic())):
                        break
                    chunk = os.read(child.stdout.fileno(), 65536)
                    if not chunk:
                        raise RuntimeError("Codex exited before replying; see codex.stderr")
                    pending.extend(chunk)
                    continue
                line, _, rest = pending.partition(b"\n")
                pending[:] = rest
                response = json.loads(line)
                if response.get("id") != request_id:
                    continue
                if "error" in response:
                    raise RuntimeError(f"{method}: {response['error']}")
                return response["result"]
            raise TimeoutError(method)

        try:
            rpc("initialize", {
                "clientInfo": {"name": "mcp_demo", "version": "1"},
                "capabilities": {"experimentalApi": True},
            }, 1)
            rpc("initialized")
            thread = rpc("thread/start", {
                "cwd": str(root), "ephemeral": True,
                "approvalPolicy": "never", "sandbox": "read-only",
            }, 2)["thread"]["id"]
            listing = rpc("mcpServerStatus/list", {"threadId": thread}, 3)
            server = next((row for row in listing["data"] if row["name"] == "demo"), None)
            if not server or "demo_status" not in server["tools"]:
                raise SystemExit("HOLD: installed client did not discover demo_status")
            print("DISCOVERED: demo/demo_status")
            result = rpc("mcpServer/tool/call", {
                "threadId": thread, "server": "demo",
                "tool": "demo_status", "arguments": {},
            }, 4)
            if result.get("isError") is True or not any(
                item.get("type") == "text" and item.get("text") == "MCP demo OK"
                for item in result["content"]
            ):
                raise SystemExit("HOLD: tool did not return the expected result")
            print("PASS: installed client returned MCP demo OK")
        finally:
            child.terminate()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
```

## 2. Validate, preview, then invoke the tool

Start in the scratch project directory, not in your normal project. The
dry run must name only `$scratch/home/.codex/config.toml` and leave that
file absent. Review its output before running the second block.

```sh
set -eu
test ! -e "$scratch/home/.codex/config.toml"
"$scratch/venv/bin/python" - "$scratch" <<'PY'
import json
import sys
from pathlib import Path

scratch = Path(sys.argv[1])
Path(".mcp-manager.yml").write_text(
    "project: two-client-demo\nservers:\n  demo:\n"
    f"    command: {json.dumps(str(scratch / 'venv/bin/python'))}\n"
    f"    args: [{json.dumps(str(Path.cwd() / 'server.py'))}]\n"
)
PY
isolated() {
  env -i PATH=/usr/bin:/bin HOME="$scratch/home" \
    CODEX_HOME="$scratch/home/.codex" XDG_CONFIG_HOME="$scratch/home/.config" \
    PYTHONDONTWRITEBYTECODE=1 "$@"
}
isolated "$scratch/venv/bin/arete-mcp" project validate
isolated "$scratch/venv/bin/arete-mcp" project export --ide codex --dry-run
test ! -e "$scratch/home/.codex/config.toml"
```

Run the next block only after confirming the dry-run destination.

```sh
isolated "$scratch/venv/bin/arete-mcp" project export --ide codex --create
test -f "$scratch/home/.codex/config.toml"
isolated "$scratch/venv/bin/python" "$PWD/probe.py" "$CODEX_BIN"
```

Expected final lines:

```text
DISCOVERED: demo/demo_status
PASS: installed client returned MCP demo OK
```

## 3. Record what passed

| Evidence stage | Record only after observing |
| --- | --- |
| Valid configuration | Validation exits successfully |
| Export preview | Expected path appears and the file stays absent |
| Write in disposable profile | Expected TOML appears with only the demo server |
| Installed-client discovery | Codex reports `demo_status` from `demo` |
| Installed-client invocation | The tool returns exactly `MCP demo OK`, without an error |

Use the exact client version, Arete MCP version, OS, transport, source
revision, outcome and failure stage in any report. Keep local paths, client
state and stderr out of shared receipts. A schema check or a successful
SDK-only probe cannot stand in for the last two rows.

### Recorded verification

- **Codex 0.164.0 / Linux / Arete MCP 1.0.4:** All five stages passed on
  December 19, 2026. The replay used a preinstalled, pinned wheel and ran
  in an isolated Linux network namespace; only loopback was present.
- **Claude Code 2.1.330 / Linux / Arete MCP 1.0.4:** See the
  [installed Claude Code walkthrough](claude-code-verification.md) for the
  separate local stdio discovery and exact-invocation proof.
- **Other clients, OAuth, remote transports and hosted model calls:** Not
  verified here. The direct-call path is documented by the
  [Codex App Server reference](https://developers.openai.com/codex/app-server/).

This documents one installed-client, local stdio path, not general client or
security certification. After checking your receipt, you can discard the
temporary directory printed by `printf '%s\n' "$scratch"`.
