#!/bin/sh
# Stop Desk Dashboard loop and restore normal Kindle UI / screensaver

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
EXT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
LOG_FILE="$EXT_DIR/dash.log"
PID_FILE="/tmp/desk-dashboard.pid"

if [ -f "$PID_FILE" ]; then
  PID="$(cat "$PID_FILE" 2>/dev/null)"
  if [ -n "$PID" ]; then
    kill "$PID" 2>/dev/null || true
  fi
  rm -f "$PID_FILE"
fi

lipc-set-prop com.lab126.powerd preventScreenSaver 0 2>/dev/null || true
lipc-set-prop com.lab126.cmd wirelessEnable 1 2>/dev/null || true

echo "[$(date '+%Y-%m-%d %H:%M:%S' 2>/dev/null || echo 'time')] Stopped Desk Dashboard and restored Kindle UI" >> "$LOG_FILE"

if command -v fbink >/dev/null 2>&1; then
  fbink -q -c -f -y 2 -m -h "Desk Dashboard Stopped. Press Home or open KOReader." 2>/dev/null || true
else
  /usr/sbin/eips -c -f 2>/dev/null || /usr/sbin/eips -c
  /usr/sbin/eips 2 2 "Desk Dashboard Stopped. Press Home." 2>/dev/null || true
fi
