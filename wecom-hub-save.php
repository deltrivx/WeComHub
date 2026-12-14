<?php
/**
 * WeComHub 2.0 配置保存与操作接口
 */

$CFG_DIR = '/boot/config/plugins/WeComHub';
$CFG     = $CFG_DIR . '/wecom.hub.cfg';
$WECOM_ENV = $CFG_DIR . '/wecom.env';
$AGENT_VARS = $CFG_DIR . '/agent-vars.conf';

header('Content-Type: application/json; charset=utf-8');

function get_api_token() {
    global $CFG;
    if (!is_file($CFG)) { return ''; }
    foreach (file($CFG, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) as $line) {
        $parts = explode('=', trim($line), 2);
        if (trim($parts[0] ?? '') === 'RELAY_PUSH_TOKEN') { return trim($parts[1] ?? ''); }
    }
    return '';
}

function fail($msg) {
    echo json_encode(['ok' => false, 'error' => $msg]);
    exit;
}

function get_cmd_port() {
    global $CFG;
    $port = 8181;
    if (is_file($CFG)) {
        foreach (file($CFG, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) as $line) {
        if (preg_match('/^\\s*LOCAL_CMD_PORT\\s*=\\s*([0-9]+)/', $line, $m)) { $port = (int)$m[1]; }
        }
    }
    return $port;
}

$action = $_POST['action'] ?? $_GET['action'] ?? 'save';
if (!in_array($action, ['get_status', 'test_send', 'sync_menu', 'save'], true)) { fail('unknown action'); }
if (session_status() !== PHP_SESSION_ACTIVE) { @session_start(); }
if (!isset($_SESSION['csrf_token']) || !hash_equals($_SESSION['csrf_token'], $_SERVER['HTTP_X_WECOMHUB_CSRF'] ?? $_POST['csrf_token'] ?? '')) {
    http_response_code(403); fail('CSRF validation failed');
}

// ---------- 1. 状态与日志查询 ----------
if ($action === 'get_status') {
    $port = get_cmd_port();
    $token = get_api_token();
    $ctx = stream_context_create(['http' => ['timeout' => 3, 'header' => "Authorization: Bearer {$token}\r\n"]]);
    $status_res = @file_get_contents("http://127.0.0.1:{$port}/api/status", false, $ctx);
    $logs_res   = @file_get_contents("http://127.0.0.1:{$port}/api/recent_logs", false, $ctx);

    $status = $status_res ? json_decode($status_res, true) : ['ok' => false, 'status' => 'stopped'];
    $logs   = $logs_res ? json_decode($logs_res, true) : ['ok' => false, 'logs' => []];

    echo json_encode([
        'ok' => true,
        'status' => $status,
        'logs' => $logs['logs'] ?? []
    ]);
    exit;
}

// ---------- 2. 测试发信 ----------
if ($action === 'test_send') {
    $payload = $_POST ?: json_decode(file_get_contents('php://input'), true);
    $recipient = is_array($payload) ? trim((string)($payload['touser'] ?? '')) : '';
    if (!preg_match('/^[A-Za-z0-9_.@-]{1,128}$/', $recipient) || $recipient === '@all') { http_response_code(400); fail('specific recipient required; @all is not allowed'); }
    $port = get_cmd_port();
    $token = get_api_token();
    $ctx = stream_context_create([
        'http' => [
            'method' => 'POST',
            'header' => "Content-Type: application/json\r\nAuthorization: Bearer {$token}\r\n",
            'content' => json_encode(['touser' => $recipient]),
            'timeout' => 15
        ]
    ]);
    $res = @file_get_contents("http://127.0.0.1:{$port}/api/test_send", false, $ctx);
    if (!$res) { fail("无法连接到本地 WeComHub 服务 (127.0.0.1:{$port})"); }
    echo $res;
    exit;
}

// ---------- 3. 同步菜单 ----------
if ($action === 'sync_menu') {
    $port = get_cmd_port();
    $token = get_api_token();
    $ctx = stream_context_create([
        'http' => [
            'method' => 'POST',
            'header' => "Content-Type: application/json\r\nAuthorization: Bearer {$token}\r\n",
            'content' => '{}',
            'timeout' => 15
        ]
    ]);
    $res = @file_get_contents("http://127.0.0.1:{$port}/api/sync_menu", false, $ctx);
    if (!$res) { fail("无法连接到本地 WeComHub 服务 (127.0.0.1:{$port})"); }
    echo $res;
    exit;
}

// ---------- 4. 保存配置 ----------
if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    fail('method not allowed');
}

$ALLOWED_KEYS = [
    'WECOM_CORP_ID','WECOM_AGENT_ID','WECOM_SECRET','WECOM_TOKEN','WECOM_AES_KEY',
    'LOCAL_CMD_PORT','RELAY_HOST','RELAY_PORT','RELAY_PUSH_TOKEN','ENABLE_CMD','RESTART_ALLOW_PREFIX',
    'NOTIFY_RELAY_HOST','NOTIFY_RELAY_PORT','NOTIFY_RELAY_PUSH_TOKEN','MIN_IMPORTANCE','TITLE','MESSAGE'
];
$existing = [];
if (is_file($CFG)) {
    foreach (file($CFG, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) as $line) {
        $line = trim($line);
        if ($line === '' || $line[0] === '#' || !str_contains($line, '=')) { continue; }
        [$k, $v] = explode('=', $line, 2);
        $existing[trim($k)] = trim($v);
    }
}
// Backfill active relay settings only when the main config has no saved value.
$agentDefaults = [];
foreach ([$AGENT_VARS, '/boot/config/plugins/dynamix/notifications/agents/WeComHub.sh'] as $source) {
    if (!is_file($source)) { continue; }
    foreach (file($source, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) as $line) {
        if (preg_match('/^\s*(RELAY_HOST|RELAY_PORT|RELAY_PUSH_TOKEN|MIN_IMPORTANCE|TITLE|MESSAGE)=(.*)$/', $line, $m)) {
            $v = trim($m[2]);
            if (strlen($v) >= 2 && (($v[0] === '"' && substr($v, -1) === '"') || ($v[0] === "'" && substr($v, -1) === "'"))) { $v = substr($v, 1, -1); }
            $agentDefaults[$m[1]] = $v;
        }
    }
}
$map = ['RELAY_HOST'=>'NOTIFY_RELAY_HOST','RELAY_PORT'=>'NOTIFY_RELAY_PORT','RELAY_PUSH_TOKEN'=>'NOTIFY_RELAY_PUSH_TOKEN','MIN_IMPORTANCE'=>'MIN_IMPORTANCE','TITLE'=>'TITLE','MESSAGE'=>'MESSAGE'];
foreach ($map as $ak=>$ck) { if (!array_key_exists($ck, $existing) && isset($agentDefaults[$ak])) { $existing[$ck] = $agentDefaults[$ak]; } }
$out = array_merge([
    'ENABLE_CMD'=>'yes','LOCAL_CMD_PORT'=>'8181','RESTART_ALLOW_PREFIX'=>'',
    'RELAY_HOST'=>'','RELAY_PORT'=>'8484','RELAY_PUSH_TOKEN'=>'',
    'NOTIFY_RELAY_HOST'=>'','NOTIFY_RELAY_PORT'=>'8484','NOTIFY_RELAY_PUSH_TOKEN'=>'',
    'MIN_IMPORTANCE'=>'normal','TITLE'=>'','MESSAGE'=>'',
    'WECOM_AGENT_ID'=>'1000007','WECOM_CORP_ID'=>'','WECOM_SECRET'=>'','WECOM_TOKEN'=>'','WECOM_AES_KEY'=>''
], $existing);
$secretKeys = ['WECOM_SECRET','WECOM_TOKEN','WECOM_AES_KEY','RELAY_PUSH_TOKEN','NOTIFY_RELAY_PUSH_TOKEN'];
if (!in_array($out['MIN_IMPORTANCE'], ['normal','warning','alert'], true)) { fail('invalid notification importance'); }
foreach (['TITLE','MESSAGE'] as $k) {
    if (strpbrk((string)$out[$k], "\r\n\0") !== false) { fail('invalid notification template'); }
}
foreach ($ALLOWED_KEYS as $k) {
    if ($k === 'ENABLE_CMD') { $out[$k] = isset($_POST[$k]) ? 'yes' : 'no'; continue; }
    if (!array_key_exists($k, $_POST)) { continue; }
    $v = trim((string)$_POST[$k]);
    $clear = ($_POST['CLEAR_'.$k] ?? '') === 'yes';
    if (in_array($k, $secretKeys, true) && $v === '' && !$clear) { continue; }
    $out[$k] = $v;
}
foreach (['LOCAL_CMD_PORT','RELAY_PORT','NOTIFY_RELAY_PORT'] as $k) {
    if (!ctype_digit((string)$out[$k]) || (int)$out[$k] < 1 || (int)$out[$k] > 65535) { fail($k.' must be a port from 1 to 65535'); }
}
foreach (['WECOM_SECRET','WECOM_TOKEN','WECOM_AES_KEY','RELAY_PUSH_TOKEN','NOTIFY_RELAY_PUSH_TOKEN'] as $k) {
    if (strpbrk((string)$out[$k], "\r\n\0") !== false) { fail('invalid credential format'); }
}
if (strpbrk((string)$out['RELAY_HOST'].(string)$out['NOTIFY_RELAY_HOST'], "\r\n\0") !== false) { fail('invalid host'); }

if (!is_dir($CFG_DIR) && !@mkdir($CFG_DIR, 0755, true)) { fail('cannot create configuration directory'); }
$lines = ["# WeComHub UI managed configuration"];
foreach ($out as $k => $v) { $lines[] = $k.'='.str_replace(["\r","\n"], '', (string)$v); }
$tmp = $CFG.'.tmp';
if (@file_put_contents($tmp, implode("\n", $lines)."\n", LOCK_EX) === false || !@chmod($tmp,0600) || !@rename($tmp,$CFG)) { @unlink($tmp); fail('cannot save configuration'); }

$agent = '/boot/config/plugins/dynamix/notifications/agents/WeComHub.sh';
if (is_file($agent)) {
    $agentValues = [
        'RELAY_HOST' => $out['NOTIFY_RELAY_HOST'],
        'RELAY_PORT' => $out['NOTIFY_RELAY_PORT'],
        'RELAY_PUSH_TOKEN' => $out['NOTIFY_RELAY_PUSH_TOKEN'],
        'MIN_IMPORTANCE' => $out['MIN_IMPORTANCE'],
        'TITLE' => $out['TITLE'],
        'MESSAGE' => $out['MESSAGE'],
    ];
    $content = file_get_contents($agent);
    $keys = array_keys($agentValues);
    $block = "############\\n";
    $escaped = static fn($v) => '"'.str_replace(['\\\\','"','$','`'], ['\\\\\\\\','\\\\"','\\\\$','\\\\`'], (string)$v).'"';
    foreach ($agentValues as $key => $value) { $block .= $key.'='.$escaped($value)."\\n"; }
    $block .= "############";
    if (preg_match('/(?m)^#{6,100}\\s*\\r?\\n.*?^#{6,100}\\s*$/s', $content)) {
        $content = preg_replace('/(?m)^#{6,100}[ \\t]*\\r?\\n.*?^#{6,100}[ \\t]*$/s', $block, $content, 1);
    } else {
        // Upgrade older agents whose assignments were outside Unraid's parsed block.
        $oldValues = [];
        foreach ($keys as $key) {
            if (preg_match('/(?m)^'.preg_quote($key, '/').'=(.*)$/', $content, $m)) {
                $raw = trim($m[1]);
                if (strlen($raw) >= 2 && (($raw[0] === '"' && substr($raw, -1) === '"') || ($raw[0] === "'" && substr($raw, -1) === "'"))) { $raw = substr($raw, 1, -1); }
                $oldValues[$key] = stripcslashes($raw);
            }
        }
        // Values just saved via this UI win; prior actual settings are backfilled only where blank.
        $content = preg_replace('/(?m)^(?:'.implode('|', array_map(static fn($k) => preg_quote($k, '/'), $keys)).')=.*\\R?/', '', $content);
        $content = preg_replace('/(?m)^export RELAY_HOST.*\\R?/', '', $content);
        foreach ($agentValues as $key => $value) { if ((string)$value === '' && isset($oldValues[$key]) && $oldValues[$key] !== $key) { $agentValues[$key] = $oldValues[$key]; } }
        $block = "############\\n";
        foreach ($agentValues as $key => $value) { $block .= $key.'='.$escaped($value)."\\n"; }
        $block .= "############";
        $content = "#!/bin/bash\\n".$block."\\n".$content;
    }
    $content = preg_replace('/(?m)^export RELAY_HOST.*$/', '', $content);
    $content = preg_replace('/(?m)^(#{6,100})\\s*$/', "$1\\nexport RELAY_HOST RELAY_PORT RELAY_PUSH_TOKEN MIN_IMPORTANCE TITLE MESSAGE", $content, 1);
    if (@file_put_contents($agent, $content, LOCK_EX) === false) { fail('cannot update notification agent config'); }
    chmod($agent, 0755);
}
$agentVars = '';
foreach (['NOTIFY_RELAY_HOST'=>'RELAY_HOST','NOTIFY_RELAY_PORT'=>'RELAY_PORT','NOTIFY_RELAY_PUSH_TOKEN'=>'RELAY_PUSH_TOKEN','MIN_IMPORTANCE'=>'MIN_IMPORTANCE','TITLE'=>'TITLE','MESSAGE'=>'MESSAGE'] as $cfgKey=>$agentKey) {
    $agentVars .= $agentKey.'='.$out[$cfgKey]."\n";
}
@file_put_contents($CFG_DIR.'/agent-vars.conf', $agentVars, LOCK_EX); @chmod($CFG_DIR.'/agent-vars.conf',0600);
@shell_exec('/etc/rc.d/rc.WeComHub restart >/dev/null 2>&1 &');
echo json_encode(['ok'=>true]);
?>
