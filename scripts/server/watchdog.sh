#!/bin/bash
# KRIKORA watchdog (runs as root on the old laptop, every minute).
# 1) Restarts krikora-api if the local API does not answer /api/v1/health.
# 2) Restarts krikora-tunnel if the public tunnel link fails 3 checks in a row.
set -u
TUNNEL_FAILS=/run/krikora-watchdog.tunnel.fails
LOG="logger -t krikora-watchdog"

if ! curl -fsS -m 5 http://127.0.0.1:8000/api/v1/health >/dev/null 2>&1; then
  sleep 3
  if ! curl -fsS -m 5 http://127.0.0.1:8000/api/v1/health >/dev/null 2>&1; then
    $LOG "local API is down, restarting krikora-api"
    systemctl restart krikora-api.service
  fi
fi

if ! systemctl is-active --quiet krikora-tunnel.service; then
  $LOG "tunnel service is not active, restarting krikora-tunnel"
  systemctl restart krikora-tunnel.service
  exit 0
fi

URL=$(journalctl -u krikora-tunnel -n 500 --no-pager 2>/dev/null | grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' | tail -1)
if [ -z "$URL" ]; then
  exit 0
fi
if curl -fsS -m 12 -o /dev/null "$URL/" 2>/dev/null; then
  rm -f "$TUNNEL_FAILS"
  exit 0
fi
fails=$(cat "$TUNNEL_FAILS" 2>/dev/null || echo 0)
fails=$((fails + 1))
echo "$fails" > "$TUNNEL_FAILS"
if [ "$fails" -ge 3 ]; then
  $LOG "public tunnel $URL failed $fails checks, restarting krikora-tunnel"
  rm -f "$TUNNEL_FAILS"
  systemctl restart krikora-tunnel.service
fi
