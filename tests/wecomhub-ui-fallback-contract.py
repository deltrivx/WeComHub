#!/usr/bin/env python3
"""Regression tests for one WeComHub notification configuration source."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PAGE=(ROOT/'WeComHub.page').read_text()
SAVE=(ROOT/'wecom-hub-save.php').read_text()
AGENT=(ROOT/'wecom-hub-notify-agent.sh').read_text()
WRAPPER=(ROOT/'scripts/agent-config-template.sh').read_text()
XML=(ROOT/'agents/WeComHub.xml').read_text()
PLG=(ROOT/'wecom.hub.plg').read_text()
def req(ok,msg):
 if not ok: raise SystemExit('FAIL '+msg)
 print('PASS '+msg)
req(PAGE.startswith('Menu="Notifications:4"\nTitle="WeComHub"\nTag="commenting"\n---\n<?php'),'valid Unraid page metadata')
req("name=\"NOTIFY_RELAY_HOST\"" in PAGE and "name=\"NOTIFY_RELAY_PUSH_TOKEN\"" in PAGE,'main WeComHub UI exposes relay configuration')
req('agent-vars.conf' not in PAGE and '$agentConfig' not in PAGE and '$agentVars' not in PAGE,'UI does not hydrate duplicate notification-agent settings')
req("$CFG = '/boot/config/plugins/WeComHub/wecom.hub.cfg'" in PAGE,'UI reads canonical main config only')
req("$agentTemplate = '/usr/local/emhttp/plugins/WeComHub/scripts/agent-config-template.sh'" in SAVE,'save writes thin notification adapter template')
req('NOTIFY_RELAY_HOST' in SAVE and 'agent-vars.conf' not in SAVE,'save stores relay settings only in canonical config')
req('RELAY_HOST=' not in WRAPPER and 'RELAY_PUSH_TOKEN=' not in WRAPPER,'Unraid adapter contains no duplicate relay variables')
req('<Variables>' not in XML and '<Name>WeComHub 通知桥接</Name>' in XML,'Unraid notification entry is a named thin bridge')
req('CFG="/boot/config/plugins/WeComHub/wecom.hub.cfg"' in AGENT and 'NOTIFY_RELAY_HOST' in AGENT and 'NOTIFY_RELAY_PUSH_TOKEN' in AGENT,'runtime relay settings come from canonical UI config')
req('agent-vars.conf' not in AGENT and 'SNAP=' not in AGENT,'runtime does not create a second settings snapshot')
req('**标题：**' not in AGENT and '详情：' in AGENT and 'text = "\\n".join(lines)' in AGENT,'WeCom message body is plain text without Markdown markers')
req('NOTIFY_RELAY_HOST' in PLG and 'legacy.update(parse(agent_path))' in PLG and 'rm -f "$SNAP"' in PLG,'upgrade migrates old UI/agent values once into main config then removes duplicate snapshot')
print('WeComHub single-source configuration tests passed')
