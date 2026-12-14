#!/usr/bin/env python3
"""Exercise UI save/hydration with isolated PHP config and no real services."""
import base64
import json
import pathlib
import re
import shutil
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
SAVE = (ROOT / "wecom-hub-save.php").read_text()
PAGE = (ROOT / "WeComHub.page").read_text()

def require(ok, message):
    if not ok:
        raise SystemExit("FAIL " + message)
    print("PASS " + message)

with tempfile.TemporaryDirectory(prefix="wecomhub-save-contract-") as td:
    base = pathlib.Path(td)
    cfgdir = base / "config"
    cfgdir.mkdir()
    agent = base / "dynamix-agent.sh"
    agentvars = cfgdir / "agent-vars.conf"
    token = "test-only-secret-sentinel"
    agent.write_text(
        'RELAY_HOST="old-agent.example"\nRELAY_PORT="8555"\n'
        'RELAY_PUSH_TOKEN="' + token + '"\nMIN_IMPORTANCE="warning"\n'
        'TITLE="$SUBJECT"\nMESSAGE="$DESCRIPTION"\n', encoding="utf-8")
    agentvars.write_text(
        "RELAY_HOST=old-agent.example\nRELAY_PORT=8555\nRELAY_PUSH_TOKEN=" + token +
        "\nMIN_IMPORTANCE=warning\nTITLE=$SUBJECT\nMESSAGE=$DESCRIPTION\n", encoding="utf-8")

    save = SAVE.replace("$CFG_DIR = '/boot/config/plugins/WeComHub';", "$CFG_DIR = '" + str(cfgdir) + "';")
    save = save.replace("'/boot/config/plugins/dynamix/notifications/agents/WeComHub.sh'", "'" + str(agent) + "'")
    save = save.replace("@shell_exec('/etc/rc.d/rc.WeComHub restart >/dev/null 2>&1 &');", "// isolated test: no service restart")
    savefile = base / "save.php"
    savefile.write_text(save, encoding="utf-8")
    data = {
        "action": "save", "ENABLE_CMD": "yes", "LOCAL_CMD_PORT": "8181",
        "RELAY_HOST": "proxy.example", "RELAY_PORT": "8484", "WECOM_AGENT_ID": "1000007",
        "WECOM_CORP_ID": "test-corp", "NOTIFY_RELAY_HOST": "ui-relay.example",
        "NOTIFY_RELAY_PORT": "9443", "MIN_IMPORTANCE": "normal",
        "TITLE": "$SUBJECT", "MESSAGE": "$DESCRIPTION"
    }
    encoded = base64.b64encode(json.dumps(data).encode()).decode()
    prelude = ('if (!function_exists("session_status")) { define("PHP_SESSION_ACTIVE",2); function session_status(){return 2;} } '
               'if (!function_exists("ctype_digit")) { function ctype_digit($s){return preg_match("/^[0-9]+$/",$s)===1;} } ')
    php_code = (
        prelude + 'if (function_exists("session_start")) { session_id("wecomhub-contract"); session_start(); } '
        '$_SESSION["csrf_token"]="test-csrf"; $_SERVER["REQUEST_METHOD"]="POST"; '
        '$_SERVER["HTTP_X_WECOMHUB_CSRF"]="test-csrf";'

        '$_POST=json_decode(base64_decode("' + encoded + '"),true); include ' + json.dumps(str(savefile)) + ';'
    )
    saved = subprocess.run(["php", "-r", php_code], text=True, capture_output=True)
    if saved.returncode:
        raise SystemExit("PHP save test failed: " + saved.stderr.strip())
    response = json.loads(saved.stdout)
    require(response.get("ok") is True, "form save returns success")

    cfg = dict(line.split("=", 1) for line in (cfgdir / "wecom.hub.cfg").read_text().splitlines()
               if line and not line.startswith("#") and "=" in line)
    agent_text = agent.read_text()
    block = re.search(r'(?m)^#{6,100}\s*\r?\n(.*?)^#{6,100}\s*$', agent_text, re.S)
    agent_cfg = dict(re.findall(r'^\s*(RELAY_HOST|RELAY_PORT|RELAY_PUSH_TOKEN|MIN_IMPORTANCE|TITLE|MESSAGE)="(.*)"$',
                                block.group(1) if block else '', re.M))
    require(cfg.get("NOTIFY_RELAY_HOST") == "ui-relay.example" and cfg.get("NOTIFY_RELAY_PORT") == "9443",
            "UI fields persisted to main config")
    require(cfg.get("NOTIFY_RELAY_PUSH_TOKEN") == token and "RELAY_PUSH_TOKEN" in agent_text and token in agent_text,
            "omitted secret is preserved and synced to agent")
    require("RELAY_HOST=\"ui-relay.example\"" in agent_text and "RELAY_PORT=\"9443\"" in agent_text,
            "UI relay fields written to active agent")

    page = PAGE.replace("$CFG = '/boot/config/plugins/WeComHub/wecom.hub.cfg';", "$CFG = '" + str(cfgdir / "wecom.hub.cfg") + "';")
    page = page.replace("'/boot/config/plugins/dynamix/notifications/agents/WeComHub.sh'", "'" + str(agent) + "'")
    page = page.replace("'/boot/config/plugins/WeComHub/agent-vars.conf'", "'" + str(agentvars) + "'")
    pagefile = base / "page.php"
    pagefile.write_text(page, encoding="utf-8")
    page_code = (prelude + 'if (function_exists("session_start")) { session_id("wecomhub-page"); session_start(); } '
                 '$_SERVER["REQUEST_METHOD"]="GET"; include ' + json.dumps(str(pagefile)) + ';')
    rendered = subprocess.run(["php", "-r", page_code], text=True, capture_output=True)
    if rendered.returncode:
        raise SystemExit("PHP page test failed: " + rendered.stderr.strip())
    rendered = rendered.stdout
    host = re.search(r'<input[^>]*name="NOTIFY_RELAY_HOST"[^>]*value="([^"]*)"', rendered)
    port = re.search(r'<input[^>]*name="NOTIFY_RELAY_PORT"[^>]*value="([^"]*)"', rendered)
    secret = re.search(r'<input[^>]*name="NOTIFY_RELAY_PUSH_TOKEN"[^>]*value=""[^>]*placeholder="([^"]*)"', rendered)
    require(host and host.group(1) == "ui-relay.example" and port and port.group(1) == "9443",
            "form load hydrates current nonsecret values")
    require(secret and secret.group(1) == "已设置（留空保留）" and token not in rendered,
            "secret presence masked without rendering literal token")

# Regression: if the active Unraid agent is blank but the saved UI snapshot exists,
# opening the WeComHub page must hydrate notification relay fields from plain KEY=value.
with tempfile.TemporaryDirectory(prefix="wecomhub-page-fallback-") as td:
    base = pathlib.Path(td)
    cfgdir = base / "config"
    cfgdir.mkdir()
    (cfgdir / "wecom.hub.cfg").write_text("WECOM_CORP_ID=test-corp\n", encoding="utf-8")
    agentvars = cfgdir / "agent-vars.conf"
    fallback_token = "fallback-token-sentinel"
    agentvars.write_text(
        "RELAY_HOST=127.0.0.1\nRELAY_PORT=8181\nRELAY_PUSH_TOKEN=" + fallback_token +
        "\nMIN_IMPORTANCE=normal\nTITLE=$SUBJECT\nMESSAGE=$DESCRIPTION\n", encoding="utf-8")
    page = PAGE.replace("$CFG = '/boot/config/plugins/WeComHub/wecom.hub.cfg';", "$CFG = '" + str(cfgdir / "wecom.hub.cfg") + "';")
    page = page.replace("'/boot/config/plugins/dynamix/notifications/agents/WeComHub.sh'", "'" + str(base / "missing-agent.sh") + "'")
    page = page.replace("'/boot/config/plugins/WeComHub/agent-vars.conf'", "'" + str(agentvars) + "'")
    pagefile = base / "page-fallback.php"
    pagefile.write_text(page, encoding="utf-8")
    page_code = (prelude + 'if (function_exists("session_start")) { session_id("wecomhub-page-fallback"); session_start(); } '
                 '$_SERVER["REQUEST_METHOD"]="GET"; include ' + json.dumps(str(pagefile)) + ';')
    rendered = subprocess.run(["php", "-r", page_code], text=True, capture_output=True)
    if rendered.returncode:
        raise SystemExit("PHP fallback page test failed: " + rendered.stderr.strip())
    html = rendered.stdout
    host = re.search(r'<input[^>]*name="NOTIFY_RELAY_HOST"[^>]*value="([^"]*)"', html)
    port = re.search(r'<input[^>]*name="NOTIFY_RELAY_PORT"[^>]*value="([^"]*)"', html)
    secret = re.search(r'<input[^>]*name="NOTIFY_RELAY_PUSH_TOKEN"[^>]*value=""[^>]*placeholder="([^"]*)"', html)
    require(host and host.group(1) == "127.0.0.1" and port and port.group(1) == "8181",
            "blank agent page hydrates relay host and port from plain UI snapshot")
    require(secret and secret.group(1) == "已设置（留空保留）" and fallback_token not in html,
            "fallback snapshot token is masked in WeComHub UI")

print("All save/hydration integration contracts passed")
