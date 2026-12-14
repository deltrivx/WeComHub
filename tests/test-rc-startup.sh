#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
SCRIPT="$ROOT/scripts/rc.WeComHub"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/proc/1234"
printf '%s\0%s\0' "$TMP/python3" "$ROOT/wecom-hub-cmd.py" > "$TMP/proc/1234/cmdline"
cat > "$TMP/python3" <<'PY'
#!/bin/sh
exit 0
PY
chmod +x "$TMP/python3"
# Confirm command lookup resolves and executes the generic runtime.
PATH="$TMP:$PATH"
[ "$(command -v python3)" = "$TMP/python3" ]
python3 -c 'import sys'
grep -F 'command -v python3' "$SCRIPT" >/dev/null
grep -F '/run/WeComHub.ready' "$SCRIPT" >/dev/null
grep -F 'proc/cmdline' "$SCRIPT" >/dev/null
if grep -F 'pkill -f' "$SCRIPT" >/dev/null; then exit 1; fi
printf 'PASS rc lifecycle static and interpreter checks\n'
