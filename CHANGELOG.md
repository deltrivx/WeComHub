# 更新日志

本文件记录 WeComHub 的版本变更。格式参考 Keep a Changelog，语言与仓库中文文档保持一致。

## [2.0.5] - 2026-12-15

修复

- **修复 Unraid 设置页无法加载**：`WeComHub.page` 补齐 Unraid 页面元数据头，避免 `Invalid .page format`。
- **修复 UI 通知配置回填**：设置页同时读取 NotificationAgents 哈希变量块与插件保存的普通 `agent-vars.conf` 快照；旧安装无需手工重填即可显示 Relay Host/端口和令牌状态。
- **修复通知代理升级恢复**：活动通知代理文件存在但 Relay Host 或 Push Token 为空时，安装/升级流程会从有效 UI 快照恢复；保存和安装均继续同步代理文件。
- **清理历史测试文案**：将旧的插件安装失败标题/正文迁移为空，通知恢复使用实际事件标题和描述。

## [2.0.0] - 2026-10-18

重大更新

- **入站验签解密自闭环（与 Notify 解耦）**：将此前运行在 VPS 或外部 Notify 的企业微信回调验签、AES-256-CBC 解密与指令分发全面收拢至插件内部。内嵌纯 Python 标准库 AES-256-CBC 与 PKCS#7 算法（约 80 行代码），**零外部依赖**（无需安装 `cryptography` C 扩展），彻底实现 Unraid 宿主机自包含运行。
- **UI 全面升级（MoviePilot 风格）**：
  - 凭据面板集中一处：`WECOM_CORP_ID`、`WECOM_AGENT_ID`、`WECOM_SECRET`、`WECOM_TOKEN`、`WECOM_AES_KEY` 统归管理；
  - 动作按钮：提供「测试连接」（一键验证 access_token 并直发测试消息）与「一键同步企微菜单」（调用 `/cgi-bin/menu/create` 刷新官方三组菜单）；
  - 状态与监控：服务运行状态灯、监听端口、实时交互与发送日志展示；
  - 重启白名单可视化展示与配置（支持 `*` 通配与前缀限制）。
- **统一凭据持久化**：统一收敛写入 `/boot/config/plugins/WeComHub/wecom.hub.cfg`，严格遵循 `0600` 权限，自动兼容老版本存量配置，升级/重装不丢凭据。
- **100% 保持既有契约**：既有白名单命令（`status`, `array`, `disk`, `temp`, `docker`, `uptime`, `restart`）及中文别名完全兼容；兼容旧版 `/exec` 与 `/notify` 接口；Unraid 原生系统通知出站链路完全独立且不受任何影响。

## [1.1.9] - 2026-10-05

修复

- **开机不再依赖网络**：插件此前把 13 个文件逐个走 `<URL>` 下载，`/usr` 又是内存 overlay（重启即失），因此每次开机都必须成功联网重装。2026-10-05 实测故障：开机瞬间网络未稳，`WeComHub.page` 下载失败 → 整个插件被 Unraid 判失败并移入 `plugins-error` → 服务、开机钩子、通知代理全部消失，且**不会自愈**（要等下一次重启才重试）。
  - 现在改为：整个插件打成单个 `txz`，由 plg 下载到**闪存** `/boot/config/plugins/WeComHub/`，开机时 plugin-manager 校验 MD5 发现文件已存在即跳过下载，**但仍会执行** `Run="upgradepkg --install-new --reinstall"` 本地解包还原 `/usr`。
  - 这一点已从 dynamix `plugin` 源码确证：文件被 `skipping` 后 `Run` 依旧执行，这正是离线安装能成立的关键。

新增

- **txz 自包含校验**：`verify-release.sh` 现在逐个检查 txz 内是否打包了全部运行时文件（含 `rc.WeComHub`、`dynamix/agents/*.xml`、`icons/*.png`、`event/started/zz-wecomhub`），缺任一个都会让开机后对应功能消失；同时反向校验**不得**打包用户配置文件，避免解包覆盖令牌。
- **`--reinstall` 防跳过**：同版本登记仍在时 `upgradepkg` 会打印 `Skipping package (already installed)` 而不解包，若此刻 `/usr` 已被清空则文件再也回不来。`--reinstall` 强制重新解包堵死这条路径。
- **打包权限归一**：改为 txz 后原先每个 `<FILE Mode="0755">` 施加的权限不再生效，tar 会把构建机的模式与 uid 带进包里，实测解包后 `rc.WeComHub` 为 `-rw-------` 属主 `UNKNOWN:UNKNOWN`，直接 Permission denied。现于打包前显式 chmod 并用 `--owner=0 --group=0` 归 root。

## [1.1.8] - 2026-10-04

修复

- **直通盘/空槽被误报为磁盘故障**：`mdNumInvalid` / `mdNumDisabled` 会把 NVMe 直通盘与未使用的空槽位一并计数。v1.1.4 中文化的 `status` / `array` 指令把「无效磁盘：2 块」展示出来，导致用户误以为磁盘有问题。
  - 旧版 `unraid_cmd.py` 源码注释已明确说明该计数属正常现象、不应告警，只有 `mdNumMissing`（真正缺失）才是故障信号；本次回归到这一正确行为。
  - 现在 `状态` 仅展示阵列状态、已安装磁盘、缺失磁盘；`阵列` 仅展示状态、校验情况、缓存池磁盘、禁用磁盘。

## [1.1.7] - 2026-10-04

新增

- **配置保存即生效（热加载）**：此前修改端口、令牌或重启前缀后，必须手动重启指令服务才生效。现改为每次请求都重新读盘加载配置：
  - 令牌 / 重启前缀**立即生效**；
  - 端口变更时自动重新监听（无需手动重启）。

修复

- 修复热加载引入的契约测试回归（测试直接改全局变量会被重载覆盖，改为对 `load_config` 打桩，适配热加载设计）。

## [1.1.6] - 2026-10-04

变更

- **中转端口改为 UI 可见可改，默认值调整为 8484**：此前端口在后台写死为 8181，用户无法在「设置 → 通知 → 通知代理」页面看到或修改它，也无法感知它依赖出口 IP 白名单。现：
  - 通知代理页面新增/更新「中转端口」项（Describe=中转端口），默认值 `8484`，说明文字写明两种端口的差异；
  - 程序本体的兜底值同步为 `8484`（仅在页面未填写时生效，UI 一旦填写以 UI 为准）；
  - 配置模板由 `agents/WeComHub.xml` 单一生成，端口不再散落在多处。

理由

- `8484` 是 VPS 上的 `wecom-api-proxy`，其防火墙规则为 `ALLOW Anywhere`，**不依赖家庭宽带出口 IP**；而 `8181` 需要对出口 IP 逐一放行，宽带拨号换 IP 后通知会静默失败（10/4 已实际发生）。
- 用户仍可在 UI 改回 `8181`（若其中转服务直接监听该端口），选择权在前端而非后台硬编码。

## [1.1.5] - 2026-10-03

修复

- **旧版兜底文案仍残留在配置里**：v1.1.4 修了“不再编造文案”和“快照只存原始值”，但此前已经写进配置文件与快照的 `TITLE=Notification` / `MESSAGE=No description` 不会被自动清除——它们作为显式值优先于动态解析，导致通知依旧显示假标题假详情、真实内容被掩盖。现由 plg 安装钩子执行迁移：识别这两个特定值并清空（视为未设置），其余用户真实值一律不动。

## [1.1.4] - 2026-10-03

修复

- **指令回复是英文**：菜单虽然是中文，但 `COMMANDS` 里跑的是裸 shell 命令（`mdcmd status`、`docker ps`、`df -h`、`uptime`、`sensors`），输出自然是英文。现为每条指令增加中文格式化函数（`fmt_status`/`fmt_array`/`fmt_disk`/`fmt_temp`/`fmt_docker`/`fmt_uptime`），回复与菜单语言一致；遇到未覆盖的状态值时保留原文，不丢信息。
- **通知正文变成模板文案**：旧版在 `SUBJECT`/`DESCRIPTION` 为空时填入 `Notification` / `No description`，而这些**已解析的兜底值**又被快照持久化并还原成配置，导致每条通知都显示假标题假详情、真实内容反而不见。现改为：
  - 不再编造占位文案，标题退到 `EVENT`（有意义）、正文退到 `CONTENT`；
  - 快照只持久化用户原始值（`RAW_TITLE`/`RAW_MESSAGE`），空值表示“跟随 subject/description”，还原后仍动态解析；
  - 增加迁移：已有配置中若混入了 `Notification` / `No description`，视为未设置并清空。

## [1.1.3] - 2026-10-02

新增

- **配置持久化**：通知 agent 在配置校验通过后，把当前变量镜像到持久化快照 `/boot/config/plugins/WeComHub/agent-vars.conf`（权限 0600）。安装钩子在配置文件缺失或仍是占位符时自动从快照还原。
  - 解决此前「误点 Delete 后重装退回占位符、需重新填写」的问题。

修复

- **快照逻辑位置错误（v1.1.2）**：v1.1.2 把快照写在 agent 配置模板内，而该文件**不在 plg 的 `<FILE>` 清单中**（正是为避免升级覆盖），导致存量用户永远拿不到快照逻辑，实测快照不生成。现移至程序本体 `wecom-hub-notify-agent.sh`（在 `<FILE>` 内，每次升级更新），可覆盖存量用户。
- **快照时机错误**：初版把快照写在 `TITLE`/`MESSAGE` 解析之前，导致这两个字段存为空值。现移至解析之后。
- **快照写入时机**：只在配置校验通过（非占位符）后才写入，避免把占位符当作有效配置保存。

## [1.1.2] - 2026-10-02

新增

- **配置持久化（解决误删丢失）**：agent 配置文件在调用程序本体前，会把变量镜像到持久化快照 `/boot/config/plugins/WeComHub/agent-vars.conf`（权限 0600）。安装钩子在下列情况自动从快照还原：配置文件不存在（全新安装 / 误点 Delete）、或仍是占位默认值。
  - 此前：误点 Delete 后重装会退回占位符，用户需重新填写。
  - 现在：重装 / 升级后自动拿回原有配置。

修复

- 还原逻辑早期版本会把 `####` 标记与变量值挤在同一行，已修正为标记独占一行。

## [1.1.1] - 2026-10-02

修复

- **升级会覆盖用户凭据（致命）**：plg 里残留一条 `<FILE>` 指向 `boot/config/plugins/dynamix/notifications/agents/WeComHub.sh`（源为含 `{0}` 的 `scripts/notify-agent.sh`）。Unraid 无条件覆盖 `<FILE>` 清单内的文件，导致用户已填的中转地址与推送令牌每次升级都被重置为占位默认值，通知与指令随之失效。已删除该条目——配置文件必须由安装钩子生成并排除在清单外。
- **此前"升级不丢配置"的验证结论作废**：验证时只比对了文件 MD5，未比对内容，真实值被覆盖未被发现。

## [1.1.0] - 2026-10-02

修复

- **存量用户升级后通知仍失效**：v1.0.9 只修了模板（新装生效），已存在的 agent 配置文件里没有 `export`，而安装钩子只在文件不存在时才生成，存量用户拿不到修复。现增加迁移：检测到缺 `export` 的配置文件就地补上（先备份 `.bak-preexport`），**不改动用户的变量值**。
- **修正版本号规则**：`v1.0.10` 因 Unraid 用 `strcmp()` 比较版本而被判定为比 `v1.0.8` 旧（`1.0.10` < `1.0.8`），无法升级。改用 `v1.1.0` 发布，`v1.0.10` 作废。规则见 DEVELOPMENT.md。

## [1.0.10] - 2026-10-02

修复

- **存量用户升级后通知仍失效**：v1.0.9 只修了模板（新装生效），但已存在的 agent 配置文件里没有 `export`，而安装钩子只在文件不存在时才生成，存量用户拿不到修复。现增加迁移：检测到缺 `export` 的配置文件，就地补上（先备份 `.bak-preexport`），**不改动用户的变量值**。

## [1.0.9] - 2026-10-02

修复

- **通知功能完全失效（严重）**：agent 配置文件用 `exec` 调用程序本体，但 shell 变量未 `export`，`exec` 不会把未导出的变量传给被调脚本，导致程序本体读到的 `RELAY_HOST` / `RELAY_PUSH_TOKEN` 恒为空，所有通知都被判定为「未配置」而静默丢弃。变量块后补 `export` 修复。
  - 症状迷惑性在于：指令侧（`wecom-hub-cmd.py`）是直接解析文件取值，所以指令返回 200 正常，而通知侧走 `exec` 链却静默失败。

## [1.0.8] - 2026-10-02

修复

- **指令服务鉴权失败（403）**：v1.0.5 把令牌从 cfg 移除后，`wecom-hub-cmd.py` 仍只从 cfg 读令牌，而 cfg 里已没有令牌，导致所有指令返回 403。现在指令侧改为优先读取通知代理配置文件（用户实际填写处）的变量块，cfg 仅作兼容回退。
- **通知代理页面左上角图标缺失**：页面按 `plugins/dynamix/icons/<小写名>.png` 查找图标，插件未提供该文件。现新增 48x48 PNG 并随插件部署。

变更

- **通知正文与变量标签中文化**：推送到企业微信的正文改为中文（事件/重要性/标题/详情）；通知代理页面的变量名、说明文字改为中文。脚本内部注释仍保持英文，避免 shell 把中文当命令执行（v1.0.5 修复过的问题）。
- `RESTART_ALLOW_PREFIX` 等指令侧配置仍在插件页，与通知侧互不重叠。

## [1.0.7] - 2026-10-02

修复

- **从旧版升级上来的用户 Test 仍报 `{0}`**：v1.0.6 的安装钩子只在文件不存在时生成，但 v1.0.5 遗留的 agent 文件已存在且带字面 `{0}`，会被跳过。现增加兼容检测：`grep -q '^{0}$'` 命中则用模板重建（先备份为 `.bak-pre106`）。

变更

- 安装钩子改用插件内的 `agent-config-template.sh` 作为生成源，不再在 plg 里内嵌一份副本，彻底消除双份维护。

## [1.0.5] - 2026-10-02

修复

- **agent 脚本中文注释导致 Test 报错**：`scripts/notify-agent.sh` 的中文注释被 shell 当成命令执行（`command not found`）。Script 段与 Variables 全部改为英文，与官方 14 个 agent 一致（官方 agent 的 Variables 零中文）。

变更

- **配置来源分离**，各自只有一个入口，不再出现“改了一处另一处不生效”：
  - 通知（出）→ 设置 → 通知 → **通知代理** → WeComHub，存 agent 脚本变量块
  - 指令（入）→ 设置 → 通知 → **WeComHub**，存 `wecom.hub.cfg`
- **不再预置任何值**：变量块只留占位符，任何设备/用户安装后自行填写即可。
- 通知侧键（`RELAY_*` / `MIN_IMPORTANCE` / `ENABLE_NOTIFY`）从 cfg 模板与插件页移除。
- `wecom-hub-save.php` 保存时保留 cfg 中不属于本页的既有键，避免覆盖面。

## [1.0.4] - 2026-10-02

修复

- **通知代理页面空白**：「设置 → 通知 → 通知代理 → WeComHub」读不到任何配置项。根因是页面从所编辑的 `.sh` 文件里的 `####...####` 变量块读取变量（`NotificationAgents.page`），而插件部署的是不含变量块的转发壳。现改为部署带 `{0}` 占位与完整实现的脚本，与官方 agent 结构一致。
- `agents/WeComHub.xml` 与 `scripts/notify-agent.sh` 的脚本体保持单一真相源，避免两处漂移。

## [1.0.3] - 2026-10-02

修复

- **插件页描述为空**：Unraid 插件管理器的「描述」列读的是 `plugins/<name>/README.md`，不是 plg 里的 `<CHANGES>`。之前没有这个文件，页面上只显示插件名。已新增并在构建时部署。
- **`rc.WeComHub` 日志时间戳空白**：`date +%F %T` 在 Unraid 的 busybox `date` 下会报 `extra operand`。改为 `+%Y-%m-%d %H:%M:%S`。
- **启动时抢 8181 端口**：旧实例尚未退出时会 `Address already in use`。启动前先回收旧进程并等待其退出。

新增

- **`restart` 支持 `*` 通配**：`RESTART_ALLOW_PREFIX` 设为 `*` 时允许重启任意容器，无需逐个配置。授权规则现为：空=禁用，`*`=任意，其他=前缀匹配。

## [1.0.2] - 2026-10-02

新增

- **通知代理定义**（`agents/WeComHub.xml`）：安装后出现在 `设置 → 通知 → 通知代理`，与内置代理同一入口，可填写变量并使用 Test 按钮。

修复

- 修复 `verify-release.sh` 的占位符正则不识别含数字的键名（如 `MD5_AGENTXML`）。
- 修复 txz 目录校验因 `grep -q` 提前退出触发 SIGPIPE（141）导致的误报。

## [1.0.1] - 2026-10-02

修复

- **指令服务契约**：固定 `POST /exec`（根路径 `/` 保留兼容）并统一返回 JSON `{"ok", "result"}`。
- **指令词汇**：增加中文别名表，中文与英文指令都可用。
- **restart 前缀白名单**：原先硬编码在环境变量里、UI 无法配置，迁移后会静默失效或不受控。现在可以在设置页配置「允许重启的容器名前缀」，留空即完全禁用（fail closed）。
- **容器名校验**：`str.isalnum()` 对中文返回 True，会放过非 ASCII 字符。现在显式限定 ASCII + `. _ -`。
- **fail closed**：未配置 `RELAY_PUSH_TOKEN` 时，指令服务拒绝全部请求，避免产生无鉴权的命令端点。
- **版本索引**：`versions/index.json` 原先只有 `latest_version`，而 `wecom-hub-update.php` 读的是 `latest`，导致检查更新恒失败。现两者都写，并让 updater 兼容两种写法。

新增

- 白名单指令：`status`、`array`、`disk`、`temp`、`docker`、`uptime`、`help` 及其中文别名。
- `tests/cmd-service-contract.py`：路径契约、鉴权、中文别名、restart 前缀约束、非法字符与响应码的契约测试（39 项）。
- `scripts/event-started.sh`：阵列启动事件钩子，保证开机自启（`rc.M` 不会遍历 `/etc/rc.d/rc.*`）。
- 卸载清理块：移除 rc 脚本、通知代理与事件钩子，保留用户配置。

## [1.0.0] - 2026-10-02

首个正式版本。把原本散落在 Unraid 上的两套企业微信脚本合并为标准插件，接入官方通知代理体系。

新增

- **通知代理定义**（`agents/WeComHub.xml`）：安装后出现在 `设置 → 通知 → 通知代理`，与内置代理同一入口，可填写变量并使用页面上的 Test 按钮。
- `WeComHub.page`：插件自身的配置页（中转地址、端口、推送令牌、本地指令端口、最低通知级别）。
- `wecom-hub-notify-agent.sh`：把 Unraid 系统通知经中转服务转发到企业微信，支持 `IMPORTANCE` 分级过滤，发送失败静默退出。
- `wecom-hub-cmd.py`：本地指令服务，监听 `LOCAL_CMD_PORT`，执行白名单只读查询，令牌使用常量时间比较。
- `scripts/rc.WeComHub`：常驻服务的启停脚本，**不依赖 `/boot/config/go`**。
- `scripts/notify-agent.sh`：dynamix notification agent 的转发副本，便于单一维护点。
- `scripts/build-release.sh` / `scripts/verify-release.sh`：构建与产物校验。
- `.github/workflows/verify.yml`：Shell 语法、PHP lint、XML 合法性、真实凭据扫描。
- `.github/workflows/build-release.yml`：打 `v*` tag 时云端构建 `wecom.hub.plg` 与 `WeComHub-<版本>.txz` 并挂到 Release。
- 文档：README、README.en、PLUGIN-README、DEVELOPMENT、RELEASES、ABOUT、SECURITY、SUPPORT、CONTRIBUTING、CHANGELOG、docs/configuration.md、docs/troubleshooting.md。

变更

- 迁移自旧方案 `/boot/config/plugins/dynamix/notifications/agents/WeCom.sh` + `.wecom.env`：配置从散落 env 文件改为统一 cfg + UI。
- 迁移自旧方案 `/boot/config/unraid-cmd/unraid_cmd.py` + user.scripts 常驻服务：由 `/etc/rc.d/rc.WeComHub` 接管 WeComHub 启停；User Scripts 仅用于 Python runtime 管理。

安全

- 页面不回显已保存令牌，只提示「已设置/未设置」。
- 仓库与文档中所有敏感值一律占位符：`RELAY_HOST`、`RELAY_PORT`、`RELAY_PUSH_TOKEN`、`LOCAL_CMD_PORT`。
- `verify.yml` 扫描 `sk-` / `ghp_` / `gho_` 前缀真实 token，命中即失败。
- 代码与归档不经本地构建上传，一律由 GitHub Actions 云端产出。

[2.0.0]: https://github.com/deltrivx/WeComHub/releases/tag/v2.0.0
[1.1.9]: https://github.com/deltrivx/WeComHub/releases/tag/v1.1.9
[1.1.8]: https://github.com/deltrivx/WeComHub/releases/tag/v1.1.8
[1.1.7]: https://github.com/deltrivx/WeComHub/releases/tag/v1.1.7
[1.1.6]: https://github.com/deltrivx/WeComHub/releases/tag/v1.1.6
[1.1.5]: https://github.com/deltrivx/WeComHub/releases/tag/v1.1.5
[1.1.4]: https://github.com/deltrivx/WeComHub/releases/tag/v1.1.4
[1.1.3]: https://github.com/deltrivx/WeComHub/releases/tag/v1.1.3
[1.1.2]: https://github.com/deltrivx/WeComHub/releases/tag/v1.1.2
[1.1.1]: https://github.com/deltrivx/WeComHub/releases/tag/v1.1.1
[1.1.0]: https://github.com/deltrivx/WeComHub/releases/tag/v1.1.0
[1.0.10]: https://github.com/deltrivx/WeComHub/releases/tag/v1.0.10
[1.0.9]: https://github.com/deltrivx/WeComHub/releases/tag/v1.0.9
[1.0.8]: https://github.com/deltrivx/WeComHub/releases/tag/v1.0.8
[1.0.7]: https://github.com/deltrivx/WeComHub/releases/tag/v1.0.7
[1.0.6]: https://github.com/deltrivx/WeComHub/releases/tag/v1.0.6
[1.0.5]: https://github.com/deltrivx/WeComHub/releases/tag/v1.0.5
[1.0.4]: https://github.com/deltrivx/WeComHub/releases/tag/v1.0.4
[1.0.3]: https://github.com/deltrivx/WeComHub/releases/tag/v1.0.3
[1.0.2]: https://github.com/deltrivx/WeComHub/releases/tag/v1.0.2
[1.0.1]: https://github.com/deltrivx/WeComHub/releases/tag/v1.0.1
[1.0.0]: https://github.com/deltrivx/WeComHub/releases/tag/v1.0.0
