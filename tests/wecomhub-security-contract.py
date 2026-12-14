#!/usr/bin/env python3
"""Offline safety contracts: no real Unraid calls, no credentials, no broadcast."""
import importlib.util
import pathlib
import re
import subprocess
import sys
import types
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[1]
checks=[]
def check(label, cond):
    checks.append((label,bool(cond)))

spec=importlib.util.spec_from_file_location('cmd',ROOT/'wecom-hub-cmd.py')
mod=importlib.util.module_from_spec(spec)
http=types.ModuleType('http.server'); http.HTTPServer=object; http.BaseHTTPRequestHandler=object
sys.modules['http.server']=http
spec.loader.exec_module(mod)

sample='''mdState=STARTED\nmdNumDisabled=2\nmdNumInvalid=2\nrdevStatus.0=DISK_NP_DSBL\nrdevId.0=\nrdevName.0=\ndiskId.0=\nrdevStatus.1=DISK_OK\nrdevId.1=WDC_ID\nrdevName.1=sdb\nrdevNumErrors.1=0\ndiskId.1=WDC_ID\nrdevStatus.29=DISK_NP_DSBL\nrdevId.29=\nrdevName.29=\ndiskId.29=\nmdResync=0\nsbNumDisks=3\n'''
mod._array_data=lambda:(mod._kv(sample),'')
a,info=mod._array_summary()
report=mod.fmt_array()
check('空 parity 槽不计为已配置成员',len(a['members'])==1 and a['members'][0]['name']=='sdb')
check('空槽禁用/invalid 计数不误报成员故障',a['healthy'] and '异常' not in report)
check('不将 sbNumDisks 当作缓存盘数', '缓存池磁盘' not in report and '3' not in report)
check('系统概览与阵列详情完全分离', '系统概览' in mod.fmt_status() and '阵列状态：' not in mod.fmt_status() and '槽位 1（sdb）' in report)
check('无校验成员明确说明保护缺失','未检测到校验成员' in report)
check('SMART 未检查范围说明', '未执行 SMART' in report)
check('阵列成员读写错误列示', '读写错误' in report)
check('uptime 使用天小时分钟格式', '运行时长：%d 天 %d 小时 %d 分钟' in (ROOT/'wecom-hub-cmd.py').read_text())
check('常量时间令牌比较',mod.constant_time_eq('a','a') and not mod.constant_time_eq('a','b'))
mod._CONFIG={'ENABLE_CMD':'no'}
check('关闭命令交互即拒绝 dispatch','已禁用' in mod.dispatch('help'))

page=(ROOT/'WeComHub.page').read_text(); js=(ROOT/'assets/WeComHub.js').read_text(); php=(ROOT/'wecom-hub-save.php').read_text(); rc=(ROOT/'scripts/rc.WeComHub').read_text()
for name in ['WECOM_CORP_ID','WECOM_AGENT_ID','WECOM_SECRET','WECOM_TOKEN','WECOM_AES_KEY','RELAY_HOST','RELAY_PORT','RELAY_PUSH_TOKEN','LOCAL_CMD_PORT','ENABLE_CMD','RESTART_ALLOW_PREFIX','NOTIFY_RELAY_HOST','NOTIFY_RELAY_PORT','NOTIFY_RELAY_PUSH_TOKEN']:
    check('UI字段 '+name, f'name="{name}"' in page)
for secret in ['WECOM_SECRET','WECOM_TOKEN','WECOM_AES_KEY','RELAY_PUSH_TOKEN','NOTIFY_RELAY_PUSH_TOKEN']:
    check('敏感字段不回显 '+secret, bool(re.search(r'name="'+secret+r'"[^>]*value=""',page)))
check('CSRF 前端头与 PHP 校验', 'X-WeComHub-CSRF' in js and 'HTTP_X_WECOMHUB_CSRF' in php)
check('通知 relay 与 qyapi egress 分开', 'NOTIFY_RELAY_HOST' in php and 'RELAY_HOST' in page)
check('测试不使用 @all', '@all' not in page and "'touser' => '@all'" not in php)
check('测试按钮要求指定用户', 'wh-test-recipient' in page and "specific recipient required" in (ROOT/'wecom-hub-cmd.py').read_text())
check('PHP 测试接口收取且校验收件人', "$payload['touser']" in php and "json_encode(['touser' => $recipient])" in php and "specific recipient required; @all is not allowed" in php)
check('页面读取旧 agent 配置且令牌仅显示设置状态', 'agent-vars.conf' in page and '已设置（留空保留）' in page and 'value=""' in page)
check('保存 API 可回填当前 agent 配置', 'Backfill active relay settings' in php and 'agent-vars.conf' in php)
agent_xml=(ROOT/'agents/WeComHub.xml').read_text(); agent_tpl=(ROOT/'scripts/agent-config-template.sh').read_text()
check('XML 不含变量名默认占位符', 'Default="RELAY_HOST"' not in agent_xml and 'Default="RELAY_PUSH_TOKEN"' not in agent_xml)
check('模板带安全解析块', '############' in agent_tpl and 'RELAY_HOST=""' in agent_tpl and 'RELAY_PUSH_TOKEN=""' in agent_tpl)
check('通知 UI 的所有 relay 模板字段写入 agent 配置', all(x in php for x in ['NOTIFY_RELAY_HOST','NOTIFY_RELAY_PORT','NOTIFY_RELAY_PUSH_TOKEN','MIN_IMPORTANCE','TITLE','MESSAGE']))
check('TLS API 请求不通过不可信 HTTP 出口回退', 'https://qyapi.weixin.qq.com/cgi-bin' in (ROOT/'wecom-hub-cmd.py').read_text())
check('生产 API 受 bearer 鉴权', '_authorized()' in (ROOT/'wecom-hub-cmd.py').read_text() and 'Authorization: Bearer' in php)
check('启动脚本用精确进程身份识别', 'service_pid()' in rc and 'pkill -f' not in rc)
check('启动脚本显式等待 Python 并验证就绪', '30' in rc and '/run/WeComHub.ready' in rc)
check('用户脚本未纳入插件构建', 'user.scripts' not in (ROOT/'scripts/build-release.sh').read_text())

for label,ok in checks: print(('PASS' if ok else 'FAIL')+' '+label)
print(f'{sum(ok for _,ok in checks)}/{len(checks)} passed')
sys.exit(0 if all(ok for _,ok in checks) else 1)
