#!/bin/bash
# WeComHub notification agent (program body).
#
# The Unraid notification-agent entry is a thin adapter. The single source of truth
# for relay credentials and formatting is the main WeComHub UI config below.
# Unraid supplies EVENT/SUBJECT/DESCRIPTION/etc as environment variables.


SCRIPTNAME=$(basename "$0")
LOG="/var/log/notify_WeComHub"

# Fill in the environment when run for a quick manual test.
# Do NOT invent placeholder text for SUBJECT / DESCRIPTION.
# Old versions filled "Notification" / "No description" here, and those
# resolved fallbacks then got persisted into the snapshot and restored as if
# they were real configuration -- so every notification showed fake template
# text instead of the real content.
EVENT="${EVENT:-Unraid Status}"
SUBJECT="${SUBJECT:-}"
DESCRIPTION="${DESCRIPTION:-}"
IMPORTANCE="${IMPORTANCE:-normal}"
CONTENT="${CONTENT:-}"
LINK="${LINK:-}"
HOSTNAME="${HOSTNAME:-$(hostname)}"

# Canonical settings are managed in Settings → WeComHub and stored in wecom.hub.cfg.
# Only fall back to inherited variables for legacy/manual invocations if a key is absent.
CFG="/boot/config/plugins/WeComHub/wecom.hub.cfg"
cfg_has() { [ -r "$CFG" ] && grep -q "^$1=" "$CFG"; }
cfg_get() { awk -v key="$1" 'index($0,key "=")==1 { print substr($0,length(key)+2); exit }' "$CFG" 2>/dev/null; }
if [ -r "$CFG" ]; then
  cfg_has NOTIFY_RELAY_HOST && RELAY_HOST="$(cfg_get NOTIFY_RELAY_HOST)"
  cfg_has NOTIFY_RELAY_PORT && RELAY_PORT="$(cfg_get NOTIFY_RELAY_PORT)"
  cfg_has NOTIFY_RELAY_PUSH_TOKEN && RELAY_PUSH_TOKEN="$(cfg_get NOTIFY_RELAY_PUSH_TOKEN)"
  cfg_has MIN_IMPORTANCE && MIN_IMPORTANCE="$(cfg_get MIN_IMPORTANCE)"
  cfg_has TITLE && TITLE="$(cfg_get TITLE)"
  cfg_has MESSAGE && MESSAGE="$(cfg_get MESSAGE)"
fi

# Empty title/message follows each real Unraid event; no legacy snapshot is written.

# Turn literal \n sequences into real line breaks.
if [[ -n "${DESCRIPTION}" ]]; then
  DESCRIPTION=${DESCRIPTION//\\r\\n/$'\n'}
  DESCRIPTION=${DESCRIPTION//\\n/$'\n'}
  DESCRIPTION=${DESCRIPTION//\\r/$'\n'}
fi
if [[ -n "${CONTENT}" ]]; then
  CONTENT=${CONTENT//\\r\\n/$'\n'}
  CONTENT=${CONTENT//\\n/$'\n'}
  CONTENT=${CONTENT//\\r/$'\n'}
fi

RELAY_HOST="${RELAY_HOST:-}"
# 默认 8484 = VPS 上的 wecom-api-proxy（防火墙对所有来源开放，免疫出口 IP 漂移）。
# 仅当通知代理页未填写该值时兜底；用户一旦在 UI 填写，以 UI 值为准。
RELAY_PORT="${RELAY_PORT:-8484}"
RELAY_PUSH_TOKEN="${RELAY_PUSH_TOKEN:-}"
MIN_IMPORTANCE="${MIN_IMPORTANCE:-normal}"

if [[ -z "${RELAY_HOST}" || -z "${RELAY_PUSH_TOKEN}" ]]; then
  echo "$(date) notification relay is not configured in WeComHub settings; skipping" >>"$LOG"
  exit 0
fi

case "${MIN_IMPORTANCE}" in
  alert)   [[ "${IMPORTANCE}" == "alert" ]] || exit 0 ;;
  warning) [[ "${IMPORTANCE}" == "alert" || "${IMPORTANCE}" == "warning" ]] || exit 0 ;;
esac

# Drop any global proxy so the request is not routed through a LAN proxy.
unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY

TITLE="${TITLE:-${SUBJECT:-${EVENT}}}"
MESSAGE="${MESSAGE:-${DESCRIPTION:-${CONTENT}}}"

export WH_EVENT="${EVENT}"
="${IMPORTANCE}"
export WH_CONTENT="${CONTENT}"
export WH_LINK="${LINK}"
export WH_HOSTNAME="${HOSTNAME}"
export WH_TITLE="${TITLE}"
export WH_MESSAGE="${MESSAGE}"
export WH_HOST="${RELAY_HOST}"
export WH_PORT="${RELAY_PORT}"
export WH_TOKEN="${RELAY_PUSH_TOKEN}"
export WH_LOG="${LOG}"

python3 - <<'PYEOF'
import json, os, time, urllib.request

host = os.environ.get("WH_HOST", "")
port = os.environ.get("WH_PORT", "8181")
token = os.environ.get("WH_TOKEN", "")

event = os.environ.get("WH_EVENT", "")
imp = os.environ.get("WH_IMPORTANCE", "normal")
content = os.environ.get("WH_CONTENT", "")
link = os.environ.get("WH_LINK", "")
hostname = os.environ.get("WH_HOSTNAME", "")
title = os.environ.get("WH_TITLE", "")
message = os.environ.get("WH_MESSAGE", "")

# Send plain text: the WeCom text API does not render Markdown delimiters.
lines = [
    "【%s 通知】" % (hostname or "Unraid"),
    "事件：%s" % event,
    "重要性：%s" % imp,
    "标题：%s" % title,
]
if message:
    lines.extend(["", "详情：", message])
if content and content != message:
    lines.extend(["", "内容：", content])
if link:
    lines.extend(["", "查看详情：%s" % link])
text = "\n".join(lines)

payload = {
    "token": token,
    "text": text,
    "event": event,
    "importance": imp,
    "content": content,
    "link": link,
}
url = "http://%s:%s/notify" % (host, port)
req = urllib.request.Request(
    url,
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"},
)
try:
    urllib.request.urlopen(req, timeout=10).read()
except Exception as e:
    # A failed notification must not affect other Unraid notification paths.
    with open(os.environ.get("WH_LOG", "/var/log/notify_WeComHub"), "a") as fh:
        fh.write("%s FAIL %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), str(e)[:200]))
PYEOF
