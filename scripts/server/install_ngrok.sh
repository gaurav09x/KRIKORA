#!/bin/bash
# One-time ngrok setup on the old laptop: authtoken, static-domain service, watchdog.
# Run from this folder as user vortex:  bash install_ngrok.sh <authtoken> <domain>
set -e
TOKEN="${1:?authtoken required}"
DOMAIN="${2:?domain required}"
HERE=$(cd "$(dirname "$0")" && pwd)
APP=/home/vortex/krikora

ngrok config add-authtoken "$TOKEN" >/dev/null
printf 'https://%s\n' "$DOMAIN" > "$APP/public_url.txt"

install -m 755 "$HERE/watchdog.sh" "$APP/watchdog.sh"
sed "s#--url=https://[^ ]*#--url=https://${DOMAIN}#" "$HERE/krikora-ngrok.service" > /tmp/krikora-ngrok.service
sudo -A install -m 644 /tmp/krikora-ngrok.service /etc/systemd/system/krikora-ngrok.service
rm -f /tmp/krikora-ngrok.service

sudo -A systemctl disable --now krikora-tunnel.service 2>/dev/null || true
sudo -A systemctl daemon-reload
sudo -A systemctl enable --now krikora-ngrok.service
sleep 6
systemctl is-active krikora-ngrok.service
systemctl is-enabled krikora-ngrok.service
journalctl -u krikora-ngrok -n 20 --no-pager | grep -iE "started tunnel|error|url|domain" | tail -4
