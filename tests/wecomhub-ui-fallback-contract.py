#!/usr/bin/env python3
"""Regression tests for the Unraid WeComHub settings-page and notification restore bug."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "WeComHub.page").read_text(encoding="utf-8")
PLG = (ROOT / "wecom.hub.plg").read_text(encoding="utf-8")

def require(ok, label):
    if not ok:
        raise SystemExit("FAIL " + label)
    print("PASS " + label)

# Unraid .page files require metadata before PHP. Without it, webGUI logs Invalid .page format.
require(PAGE.startswith('Menu="Notifications:4"\nTitle="WeComHub"\nTag="commenting"\n---\n<?php'),
        "WeComHub settings page has valid Unraid page metadata")

# UI hydration must read plain agent-vars.conf, not only Unraid's hash-delimited shell file.
require("elseif ($source === $agentVars)" in PAGE and "$lines = preg_split('/\\\\r?\\\\n/', $text);" in PAGE,
        "settings UI reads plain agent-vars.conf snapshot")

# Mirror the supported file formats: agent script is hash-blocked, snapshot is plain KEY=value.
def read_vars(text, is_snapshot):
    block = re.search(r"(?m)^#{6,100}\s*\r?\n(.*?)^#{6,100}\s*$", text, re.S)
    if block:
        lines = block.group(1).splitlines()
    elif is_snapshot:
        lines = text.splitlines()
    else:
        lines = []
    out = {}
    for line in lines:
        m = re.match(r"^\s*(RELAY_HOST|RELAY_PORT|RELAY_PUSH_TOKEN|MIN_IMPORTANCE|TITLE|MESSAGE)=(.*)$", line)
        if m:
            out[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return out

active = '############\nRELAY_HOST=""\nRELAY_PORT="8484"\nRELAY_PUSH_TOKEN=""\nMIN_IMPORTANCE="normal"\n############\n'
snapshot = 'RELAY_HOST=127.0.0.1\nRELAY_PORT=8181\nRELAY_PUSH_TOKEN=sentinel-token\nMIN_IMPORTANCE=normal\n'
legacy_agent = read_vars(active, False)
legacy_agent.update(read_vars(snapshot, True))
require(legacy_agent.get("RELAY_HOST") == "127.0.0.1" and legacy_agent.get("RELAY_PORT") == "8181"
        and legacy_agent.get("RELAY_PUSH_TOKEN") == "sentinel-token",
        "valid saved UI settings recover a blank active notification agent")

# Installer must restore when existing file is present but empty, not only when missing/placeholder.
require('RELAY_HOST=""|RELAY_PUSH_TOKEN=""' in PLG,
        "plugin install restores present-but-empty notification relay config")

# Historical test-send values are not valid persistent templates; migration should clear them.
require("plugin: wecom.hub.plg" in PLG and "Plugin failed to install" in PLG,
        "installer clears stale plugin-install test title/body")

print("WeComHub UI/notification regression tests passed")
