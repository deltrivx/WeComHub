#!/bin/bash
# Unraid NotificationAgents.page only hydrates values inside this block.
############
RELAY_HOST=""
RELAY_PORT="8484"
RELAY_PUSH_TOKEN=""
MIN_IMPORTANCE="normal"
TITLE="$SUBJECT"
MESSAGE="$DESCRIPTION"
############

# Variables must be exported: Unraid parses only the hash-delimited block above,
# and this file uses exec to call the plugin body.
export RELAY_HOST RELAY_PORT RELAY_PUSH_TOKEN MIN_IMPORTANCE TITLE MESSAGE

############
# WeComHub notification agent (configuration half).
#
# This file holds ONLY your configuration. The implementation lives in
#   /usr/local/emhttp/plugins/WeComHub/wecom-hub-notify-agent.sh
# and is updated together with the plugin. Because this file is not managed by
# the plugin, your settings survive plugin upgrades.
#
# Edit the variables through:
#   Settings -> Notification -> Notification Agents -> WeComHub
# Do not edit the block above by hand; the page regenerates it on Apply.
############


AGENT="/usr/local/emhttp/plugins/WeComHub/wecom-hub-notify-agent.sh"
if [[ -x "$AGENT" ]]; then
  exec "$AGENT"
fi

# Plugin body missing: record it instead of failing silently.
echo "$(date) plugin body not found: $AGENT" >>/var/log/notify_WeComHub
exit 0
