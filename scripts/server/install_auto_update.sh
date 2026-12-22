#!/bin/bash
# Installs the KRIKORA auto-update and watchdog timers on the old laptop.
# Run from this folder as user vortex:  bash install_auto_update.sh
# It asks for sudo once (interactive) to install units and the sudoers rule.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
APP=/home/vortex/krikora

install -m 755 "$HERE/auto-update.sh" "$APP/auto-update.sh"
install -m 755 "$HERE/watchdog.sh" "$APP/watchdog.sh"
sudo install -m 644 "$HERE/krikora-update.service" /etc/systemd/system/krikora-update.service
sudo install -m 644 "$HERE/krikora-update.timer" /etc/systemd/system/krikora-update.timer
sudo install -m 644 "$HERE/krikora-watchdog.service" /etc/systemd/system/krikora-watchdog.service
sudo install -m 644 "$HERE/krikora-watchdog.timer" /etc/systemd/system/krikora-watchdog.timer
# Allow the updater (user vortex) to restart only krikora-api without a password.
printf 'vortex ALL=(root) NOPASSWD: /usr/bin/systemctl restart krikora-api.service\n' | sudo tee /etc/sudoers.d/krikora >/dev/null
sudo chmod 440 /etc/sudoers.d/krikora
sudo visudo -cf /etc/sudoers.d/krikora
sudo systemctl daemon-reload
sudo systemctl enable --now krikora-update.timer krikora-watchdog.timer
echo "installed"
