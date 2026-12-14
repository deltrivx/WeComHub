# 配置说明

配置分两侧，各自只有一个入口：

| 侧 | 入口 | 存储位置 |
| --- | --- | --- |
| 通知（出） | 设置 → 通知 → WeComHub UI | `/boot/config/plugins/WeComHub/wecom.hub.cfg`；保存时同步 agent 脚本变量块 |
| 指令（入） | 设置 → 通知 → **WeComHub** | `/boot/config/plugins/WeComHub/wecom.hub.cfg` |

两侧互不重叠，不存在“改了一处另一处不生效”的情况。

> 以下取值均为**占位符示例**，请替换为你自己的实际值。仓库与文档不含任何真实凭据。

## 通知配置项（设置 → 通知 → WeComHub UI）

在通知代理页面填写的变量：

| 变量 | 占位符示例 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `RELAY_HOST` | `RELAY_HOST` | 空 | 中转服务地址 |
| `RELAY_PORT` | `RELAY_PORT` | `8181` | 中转服务端口 |
| `RELAY_PUSH_TOKEN` | `RELAY_PUSH_TOKEN` | 空 | 与中转服务共享的令牌 |
| `MIN_IMPORTANCE` | `normal` | `normal` | 最低通知级别：`normal`/`warning`/`alert` |
| `TITLE` | `$SUBJECT` | `$SUBJECT` | 通知标题包含哪些字段 |
| `MESSAGE` | `$DESCRIPTION` | `$DESCRIPTION` | 通知正文包含哪些字段 |

通知 relay 地址、端口、token、最低重要性及标题/正文模板可在同一 WeComHub UI 配置；点击保存会同步到 Dynamix agent 的配置块，User Scripts 不负责管理 WeComHub 服务。

## 插件配置项（cfg）

| 键 | 占位符示例 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `ENABLE_CMD` | `yes` | `yes` | 是否启用指令交互 |
| `LOCAL_CMD_PORT` | `LOCAL_CMD_PORT` | `8181` | 本地指令服务监听端口 |
| `RESTART_ALLOW_PREFIX` | 空 | 空 | 重启授权范围：空=禁用，`*`=任意容器，其他=前缀匹配 |

> 通知 UI 参数与指令侧凭据共存于该 cfg；保存时通知字段会同步至 Dynamix agent 配置块，配置入口统一。

## 为何需要中转

企业微信要求调用方 IP 落在「企业可信 IP」白名单内，因此需要一台公网 IP 固定的中转服务代发。Unraid 只把通知交给中转，本地不直连企业微信。

```
企业微信  ←→  中转服务（公网固定 IP）  ←→  WeComHub（Unraid）
```

## 指令交互

企业微信发送指令 → 中转 → 本地 `LOCAL_CMD_PORT` → 执行白名单命令 → 回传文本。

内置指令：

| 指令 | 说明 |
| --- | --- |
| `help` | 列出可用指令 |
| `status` | 阵列/磁盘概览 |
| `docker` | 容器列表 |
| `uptime` | 系统运行时间 |
| `disk` | 磁盘使用 |

`restart <容器>` 的授权由 `RESTART_ALLOW_PREFIX` 控制：

| 取值 | 行为 |
| --- | --- |
| 空（默认） | 完全禁用重启 |
| `*` | 允许重启任意容器 |
| 其他值（如 `Auto`） | 仅允许该前缀开头的容器 |

无论哪种模式，容器名都必须通过字符集校验（仅 ASCII 字母数字与 `. _ -`）且必须
真实存在；容器名作为 `docker` 参数传入而非拼接 shell，因此通配模式不会引入命令注入面。
