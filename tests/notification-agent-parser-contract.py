#!/usr/bin/env python3
"""Regression tests for single-source WeComHub settings and thin Unraid agent."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
T=(ROOT/'scripts/agent-config-template.sh').read_text()
X=(ROOT/'agents/WeComHub.xml').read_text()
S=(ROOT/'wecom-hub-save.php').read_text()
P=(ROOT/'wecom.hub.plg').read_text()
N=(ROOT/'wecom-hub-notify-agent.sh').read_text()
def req(ok,msg):
 if not ok: raise SystemExit('FAIL '+msg)
 print('PASS '+msg)
req('<Variables>' not in X and '<Name>WeComHub 通知桥接</Name>' in X,'Unraid shows one clearly named thin notification bridge, with no duplicate fields')
req('RELAY_HOST=' not in T and 'RELAY_PUSH_TOKEN=' not in T and 'exec "$AGENT"' in T,'agent template contains no second copy of relay settings')
req("$agentTemplate = '/usr/local/emhttp/plugins/WeComHub/scripts/agent-config-template.sh'" in S and 'file_put_contents($agent, $wrapper' in S,'UI save keeps only a thin Unraid adapter')
req('agent-vars.conf' not in S and 'RELAY_HOST' not in S.split("$agent =",1)[1].split("@shell_exec",1)[0],'UI save does not write a duplicate notification config store')
req('CFG="/boot/config/plugins/WeComHub/wecom.hub.cfg"' in N and 'NOTIFY_RELAY_HOST' in N and 'NOTIFY_RELAY_PUSH_TOKEN' in N,'runtime reads canonical WeComHub main config')
req('agent-vars.conf' not in N and 'SNAP=' not in N,'runtime does not write duplicate config snapshots')
req('**标题：**' not in N and '[查看详情](' not in N and 'text = "\\n".join(lines)' in N,'WeCom text message has no literal Markdown syntax')
req('NOTIFY_RELAY_HOST' in P and 'legacy.update(parse(agent_path))' in P and 'rm -f "$SNAP"' in P,'installer migrates legacy settings once to canonical main config')
req('plugin: wecom.hub.plg' in P and 'Plugin failed to install' in P,'installer cleans known stale test title and body')
print('Single-source notification-agent contracts passed')
