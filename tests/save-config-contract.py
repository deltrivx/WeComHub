#!/usr/bin/env python3
"""Exercise WeComHub UI save with an isolated config and thin Unraid adapter."""
import base64,json,pathlib,re,subprocess,tempfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
SAVE=(ROOT/'wecom-hub-save.php').read_text()
PAGE=(ROOT/'WeComHub.page').read_text()
WRAPPER=(ROOT/'scripts/agent-config-template.sh').read_text()
def req(ok,msg):
 if not ok: raise SystemExit('FAIL '+msg)
 print('PASS '+msg)
with tempfile.TemporaryDirectory(prefix='wecomhub-single-source-') as td:
 b=pathlib.Path(td); cfgdir=b/'config'; cfgdir.mkdir(); agent=b/'agent.sh'; template=b/'agent-template.sh'
 template.write_text(WRAPPER)
 agent.write_text('#!/bin/bash\n# previous thin bridge; contains no relay fields\n')
 save=SAVE.replace("$CFG_DIR = '/boot/config/plugins/WeComHub';", "$CFG_DIR = '"+str(cfgdir)+"';")
 save=save.replace("'/boot/config/plugins/dynamix/notifications/agents/WeComHub.sh'", "'"+str(agent)+"'")
 save=save.replace("'/usr/local/emhttp/plugins/WeComHub/scripts/agent-config-template.sh'", "'"+str(template)+"'")
 save=save.replace("@shell_exec('/etc/rc.d/rc.WeComHub restart >/dev/null 2>&1 &');", "// isolated test: no service restart")
 sf=b/'save.php'; sf.write_text(save)
 data={"action":"save","ENABLE_CMD":"yes","LOCAL_CMD_PORT":"8181","RELAY_HOST":"api-proxy.example","RELAY_PORT":"8484","WECOM_AGENT_ID":"1000007","WECOM_CORP_ID":"test-corp","NOTIFY_RELAY_HOST":"127.0.0.1","NOTIFY_RELAY_PORT":"8181","NOTIFY_RELAY_PUSH_TOKEN":"sentinel-notify-token","MIN_IMPORTANCE":"normal","TITLE":"","MESSAGE":""}
 enc=base64.b64encode(json.dumps(data).encode()).decode()
 pre='if (!function_exists("session_status")) { define("PHP_SESSION_ACTIVE",2); function session_status(){return 2;} } if (!function_exists("ctype_digit")) { function ctype_digit($s){return preg_match("/^[0-9]+$/",$s)===1;} } '
 code=pre+'if(function_exists("session_start")){session_id("single-save");session_start();} $_SESSION["csrf_token"]="test"; $_SERVER["REQUEST_METHOD"]="POST"; $_SERVER["HTTP_X_WECOMHUB_CSRF"]="test"; $_POST=json_decode(base64_decode("'+enc+'"),true); include '+json.dumps(str(sf))+';'
 r=subprocess.run(['php','-r',code],text=True,capture_output=True)
 if r.returncode: raise SystemExit(r.stderr)
 req(json.loads(r.stdout).get('ok') is True,'UI save returns success')
 config=dict(x.split('=',1) for x in (cfgdir/'wecom.hub.cfg').read_text().splitlines() if x and not x.startswith('#') and '=' in x)
 req(config.get('NOTIFY_RELAY_HOST')=='127.0.0.1' and config.get('NOTIFY_RELAY_PORT')=='8181','relay settings persist in main WeComHub config')
 req(config.get('NOTIFY_RELAY_PUSH_TOKEN')=='sentinel-notify-token','relay token persists in main config')
 at=agent.read_text()
 req('wecom-hub-notify-agent.sh' in at and 'RELAY_HOST=' not in at and 'RELAY_PUSH_TOKEN=' not in at,'Unraid notification agent remains a thin bridge without duplicate settings')
 req(not (cfgdir/'agent-vars.conf').exists(),'UI save does not generate duplicate agent-vars snapshot')
 page=PAGE.replace("$CFG = '/boot/config/plugins/WeComHub/wecom.hub.cfg';", "$CFG = '"+str(cfgdir/'wecom.hub.cfg')+"';")
 pf=b/'page.php';pf.write_text(page)
 code=pre+'if(function_exists("session_start")){session_id("single-page");session_start();} $_SERVER["REQUEST_METHOD"]="GET"; include '+json.dumps(str(pf))+';'
 r=subprocess.run(['php','-r',code],text=True,capture_output=True)
 if r.returncode: raise SystemExit(r.stderr)
 html=r.stdout
 req('value="127.0.0.1"' in html and 'value="8181"' in html,'main settings page reloads persisted notification relay values')
 req('value="sentinel-notify-token"' not in html and '已设置（留空保留）' in html,'relay token remains masked in UI')
print('WeComHub single-source save integration contracts passed')
