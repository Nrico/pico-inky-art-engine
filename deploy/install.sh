#!/bin/bash
# Installs usb_time_sync.py as a per-user launchd LaunchAgent: starts at
# login, restarts if the Pico gets unplugged and reconnects.
# Re-run this any time after editing the plist template to pick up changes.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LABEL="com.deskcompanion.usbtimesync"
PLIST_DEST="$HOME/Library/LaunchAgents/${LABEL}.plist"
UID_N="$(id -u)"

# REPO_DIR is on the external /Volumes/Blue USB drive -- see the plist
# template's comment for why logs can't live there too.
LOG_DIR="$HOME/Library/Logs/${LABEL}"

if [ ! -x "$REPO_DIR/.venv/bin/python3" ]; then
    echo "No venv at $REPO_DIR/.venv — run this first:" >&2
    echo "  python3 -m venv .venv && .venv/bin/pip install -r requirements.txt" >&2
    exit 1
fi

mkdir -p "$LOG_DIR"
mkdir -p "$HOME/Library/LaunchAgents"

sed \
    -e "s#__REPO_DIR__#${REPO_DIR}#g" \
    -e "s#__PYTHON__#${REPO_DIR}/.venv/bin/python3#g" \
    -e "s#__LOG_DIR__#${LOG_DIR}#g" \
    "$REPO_DIR/deploy/com.deskcompanion.usbtimesync.plist.template" > "$PLIST_DEST"

plutil -lint "$PLIST_DEST" >/dev/null

launchctl bootout "gui/${UID_N}" "$PLIST_DEST" 2>/dev/null || true
launchctl bootstrap "gui/${UID_N}" "$PLIST_DEST"
launchctl enable "gui/${UID_N}/${LABEL}"

echo "Installed and started ${LABEL}."
echo "  logs:   $LOG_DIR/usbtimesync.out.log, usbtimesync.err.log"
echo "  status: launchctl print gui/${UID_N}/${LABEL}"
echo "  stop:   deploy/uninstall.sh"
