#!/bin/bash
# Single-source Unraid notification adapter.
# Notification relay settings are managed only in the WeComHub main settings page
# and persisted in /boot/config/plugins/WeComHub/wecom.hub.cfg.
# Unraid's Notification Agents page merely enables/disables this adapter.
AGENT="/usr/local/emhttp/plugins/WeComHub/wecom-hub-notify-agent.sh"
if [[ -x "$AGENT" ]]; then
  exec "$AGENT"
fi
printf '[%s] plugin body not found: %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$AGENT" >>/var/log/notify_WeComHub
exit 0
