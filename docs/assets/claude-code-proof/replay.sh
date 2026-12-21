#!/usr/bin/env bash
set -euo pipefail
umask 077
here=$(cd -- "$(dirname -- "$0")" && pwd)
if [ "$#" -ne 3 ]; then
  echo "Usage: bash replay.sh /absolute/path/to/arete-mcp /absolute/path/to/python /absolute/path/to/claude" >&2
  exit 2
fi
arete=$1 python=$2 claude=$3
for path in "$arete" "$python" "$claude"; do
  [[ $path = /* && -x $path ]] || exit 2
done
work=$(mktemp -d /tmp/arete-claude-docs.XXXXXXXX)
trap 'rm -rf -- "$work"' EXIT
mkdir "$work/tmp" "$work/home" "$work/home/.claude" "$work/project"
cp "$here/server.py" "$here/mock.py" "$work/project/"
"$python" - <<'PY'
from importlib.metadata import version
assert (version("arete-mcp"), version("mcp")) == ("1.0.4", "2.4.0")
PY
env -i HOME="$work/home" TMPDIR="$work/tmp" PATH=/usr/bin:/bin "$claude" --version
"$python" - "$work" "$python" <<'PY'
import json,sys
from pathlib import Path
w=Path(sys.argv[1]); project=w/"project"
(project/".mcp-manager.yml").write_text(json.dumps({"project":"two-client-demo","servers":{"demo":{"command":sys.argv[2],"args":[str(project/"server.py")]}}}))
PY
run_local() {
  env -i HOME="$work/home" TMPDIR="$work/tmp" PATH=/usr/bin:/bin \
    bwrap --unshare-net --die-with-parent --ro-bind / / --dev /dev --proc /proc \
    --bind "$work" "$work" --chdir "$work/project" "$@"
}
run_local "$arete" project export --ide claude-code --path "$work/project" --create --dry-run
test ! -e "$work/home/.claude.json"
run_local "$arete" project export --ide claude-code --path "$work/project" --create
"$python" - "$work" "$python" <<'PY'
import json,sys
from pathlib import Path
w=Path(sys.argv[1]); s=json.loads((w/"home/.claude.json").read_text())["mcpServers"]
assert s=={"demo":{"command":sys.argv[2],"args":[str(w/"project/server.py")]}}
print("Fresh profile contains the expected single stdio server.")
PY
run_local /usr/bin/timeout 55 "$python" "$work/project/mock.py" "$work" "$claude" || {
  echo "Native verification failed; no hosted fallback was attempted." >&2
  exit 1
}
