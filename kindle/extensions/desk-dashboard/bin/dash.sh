#!/bin/sh
# Kindle PW3 (fw 5.16.2.1.1) Fetch-Render-DeepSleep Desk Dashboard loop

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
EXT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
CONF_FILE="$EXT_DIR/config.env"
LOG_FILE="$EXT_DIR/dash.log"
PID_FILE="/tmp/desk-dashboard.pid"
IMG_TMP="/tmp/dashboard.png"
IMG_HASH_FILE="/tmp/dashboard.sha"

# Defaults (overridden by config.env)
DASHBOARD_URL=""
REFRESH_MINUTES=30
QUIET_START_HOUR=23
QUIET_END_HOUR=6
FULL_CLEAR_EVERY=10
WIFI_TIMEOUT=45
LOW_BATTERY_PCT=15

if [ -f "$CONF_FILE" ]; then
  . "$CONF_FILE"
fi

log() {
  TS="$(date '+%Y-%m-%d %H:%M:%S' 2>/dev/null || echo 'time')"
  echo "[$TS] $*" >> "$LOG_FILE"
  # Keep log compact (~200 lines)
  if [ -f "$LOG_FILE" ]; then
    LINES="$(wc -l < "$LOG_FILE" 2>/dev/null || echo 0)"
    if [ "$LINES" -gt 220 ]; then
      tail -n 150 "$LOG_FILE" > "${LOG_FILE}.tmp" && mv "${LOG_FILE}.tmp" "$LOG_FILE"
    fi
  fi
}

stage_exec() {
  SRC="$1"
  DST="$2"
  if [ -n "$SRC" ] && [ -x "$SRC" ]; then
    echo "$SRC"
    return 0
  fi
  if [ -n "$SRC" ] && [ -f "$SRC" ]; then
    if [ ! -x "$DST" ] || [ "$SRC" -nt "$DST" ]; then
      cp "$SRC" "$DST" && chmod +x "$DST"
    fi
    if [ -x "$DST" ]; then
      echo "$DST"
      return 0
    fi
  fi
  return 1
}

find_curl() {
  for cand in "$EXT_DIR/bin/curl" "/mnt/us/koreader/curl" "/usr/bin/curl" "$(command -v curl 2>/dev/null)"; do
    RES="$(stage_exec "$cand" "/tmp/dash_curl")"
    if [ -n "$RES" ]; then
      echo "$RES"
      return 0
    fi
  done
  return 1
}

find_fbink() {
  for cand in "$(command -v fbink 2>/dev/null)" \
              "$EXT_DIR/bin/fbink" \
              "/mnt/us/extensions/MRInstaller/bin/KHF/fbink" \
              "/mnt/us/extensions/MRInstaller/bin/PW2/fbink" \
              "/mnt/us/koreader/fbink"; do
    RES="$(stage_exec "$cand" "/tmp/dash_fbink")"
    if [ -n "$RES" ]; then
      echo "$RES"
      return 0
    fi
  done
  return 1
}

draw_message() {
  MSG="$1"
  FBINK_BIN="$(find_fbink)"
  if [ -n "$FBINK_BIN" ]; then
    "$FBINK_BIN" -q -y 1 -m -h "$MSG" 2>/dev/null || true
  else
    /usr/sbin/eips 1 1 "$MSG" 2>/dev/null || true
  fi
}

draw_image() {
  IMG="$1"
  FULL_FLASH="$2"
  FBINK_BIN="$(find_fbink)"
  if [ -n "$FBINK_BIN" ]; then
    if [ "$FULL_FLASH" = "1" ]; then
      "$FBINK_BIN" -c -f -g "file=$IMG,w=1072,h=1448" 2>/dev/null || "$FBINK_BIN" -c -f -g "file=$IMG"
    else
      "$FBINK_BIN" -c -g "file=$IMG,w=1072,h=1448" 2>/dev/null || "$FBINK_BIN" -c -g "file=$IMG"
    fi
  else
    if [ "$FULL_FLASH" = "1" ]; then
      /usr/sbin/eips -c -f 2>/dev/null || /usr/sbin/eips -c
    else
      /usr/sbin/eips -c
    fi
    /usr/sbin/eips -g "$IMG"
  fi
}

read_battery_pct() {
  for f in /sys/class/power_supply/*/capacity; do
    if [ -r "$f" ]; then
      cat "$f"
      return 0
    fi
  done
  echo "100"
}

wifi_on_wait() {
  lipc-set-prop com.lab126.cmd wirelessEnable 1 2>/dev/null || true
  ELAPSED=0
  while [ "$ELAPSED" -lt "$WIFI_TIMEOUT" ]; do
    STATE="$(lipc-get-prop com.lab126.wifid cmState 2>/dev/null || echo '')"
    if [ "$STATE" = "CONNECTED" ]; then
      return 0
    fi
    if ip route 2>/dev/null | grep -q '^default'; then
      return 0
    fi
    sleep 2
    ELAPSED=$((ELAPSED + 2))
  done
  return 1
}

wifi_off() {
  lipc-set-prop com.lab126.cmd wirelessEnable 0 2>/dev/null || true
}

fetch_and_render() {
  CYCLE="$1"
  if [ -z "$DASHBOARD_URL" ] || echo "$DASHBOARD_URL" | grep -q "YOUR_GITHUB_USERNAME"; then
    log "ERROR: DASHBOARD_URL not configured in $CONF_FILE"
    draw_message "Set DASHBOARD_URL in extensions/desk-dashboard/config.env"
    return 1
  fi

  CURL_BIN="$(find_curl)"
  if [ -z "$CURL_BIN" ]; then
    log "ERROR: No curl binary found"
    draw_message "curl binary missing"
    return 1
  fi

  CA_ARG=""
  if [ -r "$EXT_DIR/bin/cacert.pem" ]; then
    CA_ARG="--cacert $EXT_DIR/bin/cacert.pem"
  fi

  if ! wifi_on_wait; then
    log "WARN: Wi-Fi connection timed out after ${WIFI_TIMEOUT}s"
    return 1
  fi

  # Brief DNS settle
  sleep 2
  rm -f "$IMG_TMP"
  # shellcheck disable=SC2086
  if ! "$CURL_BIN" -fsSL --max-time 30 $CA_ARG -o "$IMG_TMP" "$DASHBOARD_URL"; then
    log "ERROR: Failed to download $DASHBOARD_URL"
    return 1
  fi

  # Verify PNG magic header (\x89PNG)
  MAGIC="$(dd if="$IMG_TMP" bs=1 count=4 2>/dev/null | od -An -tx1 | tr -d ' \n')"
  if [ "$MAGIC" != "89504e47" ]; then
    log "ERROR: Downloaded file is not a valid PNG (magic=$MAGIC)"
    return 1
  fi

  NEW_HASH="$(md5sum "$IMG_TMP" 2>/dev/null | awk '{print $1}')"
  OLD_HASH="$(cat "$IMG_HASH_FILE" 2>/dev/null || echo '')"
  FULL_FLASH=0
  if [ "$CYCLE" -eq 0 ] || [ $((CYCLE % FULL_CLEAR_EVERY)) -eq 0 ]; then
    FULL_FLASH=1
  fi

  if [ "$NEW_HASH" != "$OLD_HASH" ] || [ "$FULL_FLASH" -eq 1 ]; then
    draw_image "$IMG_TMP" "$FULL_FLASH"
    echo "$NEW_HASH" > "$IMG_HASH_FILE"
    log "Rendered dashboard (cycle=$CYCLE full=$FULL_FLASH hash=$NEW_HASH)"
  else
    log "Image unchanged (cycle=$CYCLE hash=$NEW_HASH); skipped redraw"
  fi

  BAT_PCT="$(read_battery_pct)"
  if [ "$BAT_PCT" -le "$LOW_BATTERY_PCT" ] 2>/dev/null; then
    draw_message "LOW BATTERY: ${BAT_PCT}%"
    log "WARN: Low battery ${BAT_PCT}%"
  fi
  return 0
}

compute_sleep_seconds() {
  CUR_H="$(date '+%H' 2>/dev/null || echo 12)"
  CUR_M="$(date '+%M' 2>/dev/null || echo 0)"
  CUR_H="${CUR_H#0}"
  CUR_M="${CUR_M#0}"
  [ -z "$CUR_H" ] && CUR_H=0
  [ -z "$CUR_M" ] && CUR_M=0

  if [ "$QUIET_START_HOUR" -gt "$QUIET_END_HOUR" ]; then
    if [ "$CUR_H" -ge "$QUIET_START_HOUR" ] || [ "$CUR_H" -lt "$QUIET_END_HOUR" ]; then
      if [ "$CUR_H" -ge "$QUIET_START_HOUR" ]; then
        HOURS_LEFT=$((24 - CUR_H + QUIET_END_HOUR))
      else
        HOURS_LEFT=$((QUIET_END_HOUR - CUR_H))
      fi
      SECS=$((HOURS_LEFT * 3600 - CUR_M * 60))
      if [ "$SECS" -gt 300 ]; then
        echo "$SECS"
        return 0
      fi
    fi
  fi
  echo $((REFRESH_MINUTES * 60))
}

rtc_sleep() {
  SECS="$1"
  log "Entering deep sleep for ${SECS}s"
  sync
  sleep 1
  if [ -e /dev/rtc1 ]; then
    rtcwake -d /dev/rtc1 -m mem -s "$SECS" >> "$LOG_FILE" 2>&1 && return 0
  fi
  if [ -e /dev/rtc0 ]; then
    rtcwake -d /dev/rtc0 -m mem -s "$SECS" >> "$LOG_FILE" 2>&1 && return 0
  fi
  log "WARN: rtcwake unavailable; falling back to sleep"
  sleep "$SECS"
}

MODE="${1:---once}"

case "$MODE" in
  --once)
    log "Running Fetch Once (Test Mode)"
    if fetch_and_render 0; then
      log "Test fetch succeeded"
    else
      draw_message "Dashboard fetch failed - see dash.log"
    fi
    ;;
  --loop)
    echo "$$" > "$PID_FILE"
    log "Starting Dashboard Loop (PID=$$)"
    lipc-set-prop com.lab126.powerd preventScreenSaver 1 2>/dev/null || true
    CYCLE=0
    while true; do
      fetch_and_render "$CYCLE" || true
      wifi_off
      SLEEP_SECS="$(compute_sleep_seconds)"
      rtc_sleep "$SLEEP_SECS"
      CYCLE=$((CYCLE + 1))
    done
    ;;
  *)
    echo "Usage: $0 [--once|--loop]"
    exit 1
    ;;
esac
