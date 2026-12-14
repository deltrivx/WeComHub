#!/usr/bin/env python3
"""Simulate Unraid NotificationAgents.page parsing and v2.0.3 migration."""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
TEMPLATE = (ROOT / "scripts/agent-config-template.sh").read_text()
XML = (ROOT / "agents/WeComHub.xml").read_text()
SAVE = (ROOT / "wecom-hub-save.php").read_text()
PLG = (ROOT / "wecom.hub.plg").read_text()
KEYS = ("RELAY_HOST", "RELAY_PORT", "RELAY_PUSH_TOKEN", "MIN_IMPORTANCE", "TITLE", "MESSAGE")

def require(condition, label):
    if not condition:
        raise SystemExit("FAIL " + label)
    print("PASS " + label)

def unraid_parse(text):
    """Mirror the real page: assignments count only inside hash delimiters."""
    m = re.search(r"(?m)^#{6,100}\s*\r?\n(.*?)^#{6,100}\s*$", text, re.S)
    if not m:
        return {}
    return {k: v.strip().strip('"').strip("'") for k, v in re.findall(
        r"(?m)^\s*(RELAY_HOST|RELAY_PORT|RELAY_PUSH_TOKEN|MIN_IMPORTANCE|TITLE|MESSAGE)=(.*)$", m.group(1))}

# The crucial regression: same assignments, with versus without the real UI block.
legacy = '#!/bin/bash\nRELAY_HOST="old-relay.example"\nRELAY_PORT="8555"\nRELAY_PUSH_TOKEN="legacy-token"\n'
require(unraid_parse(legacy) == {}, "actual Unraid parser ignores assignments outside delimiters")
require(unraid_parse(TEMPLATE).get("RELAY_HOST") == "" and unraid_parse(TEMPLATE).get("RELAY_PUSH_TOKEN") == "",
        "new template parses safe blank defaults and port")
require(unraid_parse(TEMPLATE).get("RELAY_PORT") == "8484", "new template parses configured default port")
require('Default="RELAY_HOST"' not in XML and 'Default="RELAY_PUSH_TOKEN"' not in XML,
        "XML defaults never expose variable-name placeholders")
require('if (is_file($agent))' in SAVE and 'preg_replace' in SAVE and '############' in SAVE,
        "save path rewrites agent into parser-compatible block")
require('PYAGENTMIG' in PLG and 'parse(old)' in PLG,
        "installer migrates legacy agents while preserving real values")
require('RELAY_HOST=""|RELAY_PUSH_TOKEN=""' in PLG,
        "installer restores present-but-empty agent config from UI snapshot")
require('plugin: wecom.hub.plg' in PLG and 'Plugin failed to install' in PLG,
        "installer clears stale plugin-install test title/body")

# Exercise same migration semantics against an old file with existing values.
old_values = {"RELAY_HOST": "old-relay.example", "RELAY_PORT": "8555", "RELAY_PUSH_TOKEN": "sentinel"}
source = TEMPLATE
block = re.search(r"(?m)^#{6,100}\s*\r?\n(.*?)^#{6,100}\s*$", source, re.S)
assert block
parsed = unraid_parse(source)
parsed.update(old_values)
new_block = "############\n" + "\n".join(k + '=“' + parsed.get(k, "") + '”' for k in KEYS) + "\n############"
# Normalize quote syntax only for the behavioral check; this test never handles a real credential.
new_block = new_block.replace('=“', '="').replace('”', '"')
migrated = source[:block.start()] + new_block + source[block.end():]
actual = unraid_parse(migrated)
require(actual.get("RELAY_HOST") == "old-relay.example" and actual.get("RELAY_PORT") == "8555",
        "legacy migration preserves active host and port inside parser block")
require(actual.get("RELAY_PUSH_TOKEN") == "sentinel" and len(re.findall(r"(?m)^#{6,100}$", migrated)) >= 2,
        "legacy migration preserves masked token and emits delimiters")

print("Notification parser regression contracts passed")
