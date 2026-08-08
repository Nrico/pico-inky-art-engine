#!/bin/bash
# Stops and removes the usb_time_sync launchd LaunchAgent.
set -euo pipefail

LABEL="com.deskcompanion.usbtimesync"
PLIST_DEST="$HOME/Library/LaunchAgents/${LABEL}.plist"
UID_N="$(id -u)"

launchctl bootout "gui/${UID_N}" "$PLIST_DEST" 2>/dev/null || true
rm -f "$PLIST_DEST"

echo "Uninstalled ${LABEL}."
