# KRIKORA SERVER (old laptop)

The KRIKORA API runs permanently on the old Ubuntu laptop (host `vortex`, LAN IP `192.168.1.2`).

## Addresses

| Link | Use |
|---|---|
| `https://underdone-zealous-self.ngrok-free.dev` | Public HTTPS address (fixed ngrok free static domain). This is the app default. |
| `http://192.168.1.2:8000` | LAN address (same Wi-Fi as the laptop). |

The ngrok free plan limits monthly traffic (see the ngrok dashboard). A normal browser request to the ngrok
free domain shows an ngrok warning page; the Android app and the preview send the header
`ngrok-skip-browser-warning: true` to skip it.

## What is installed

- Project copy: `/home/vortex/krikora` (backend code, `data/models`, `data/reports`, `data/manifests`, `data/app_release.json`, `.env` with the API keys, mode 600).
- Uploaded APK: `/home/vortex/krikora/data/releases/krikora-latest.apk` (served by `GET /api/v1/app/download`).
- GitHub source clone: `/home/vortex/krikora-src` (public repo `gaurav09x/KRIKORA`, branch `main`).
- Python 3.11 venv: `/home/vortex/krikora/.venv` (installed with `uv`).
- PostgreSQL 18: database `krikora` restored from the Windows PC (26,797 matches). User `postgres`, password in `.env` / default.
- ngrok config: `/home/vortex/.config/ngrok/ngrok.yml` (mode 600, authtoken). Public URL file: `/home/vortex/krikora/public_url.txt`.
- systemd units:
  - `krikora-api.service` — uvicorn on `0.0.0.0:8000`, user `vortex`, `Restart=always`. Enabled at boot.
  - `krikora-ngrok.service` — ngrok tunnel to port 8000 with the fixed domain, `Restart=always`. Enabled at boot.
  - `krikora-tunnel.service` — old cloudflared quick tunnel. Disabled (kept as fallback).
  - `krikora-update.timer` — runs `auto-update.sh` every minute. Enabled at boot.
  - `krikora-watchdog.timer` — runs `watchdog.sh` every minute. Enabled at boot.
  - `postgresql.service` — enabled at boot.
- Lid close does not suspend: `/etc/systemd/logind.conf.d/99-krikora.conf` sets `HandleLidSwitch=ignore`.
- UFW: port 8000 allowed only from `192.168.1.0/24`; port 22 allowed.

## Auto update (if something changed)

Flow: change code on the Windows PC -> PC loop commits and pushes `main` -> laptop pulls and restarts safely.

- **Windows PC:** a hidden logon loop (`scripts/auto_deploy_loop.vbs`, started at logon by the `KRIKORA Auto Deploy` value in `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`) runs `scripts/auto_deploy.ps1` every 2 minutes. If `backend/app`, `requirements.txt`, `data/manifests` or `data/app_release.json` changed, it commits and pushes to GitHub `main`. Log: `logs/auto_deploy.log`. To stop it: remove that Run value and end `wscript.exe` in Task Manager. To run it now: `powershell -ExecutionPolicy Bypass -File scripts/auto_deploy.ps1`.
- **Old laptop:** `krikora-update.timer` runs `/home/vortex/krikora/auto-update.sh` every minute. It fetches GitHub `main`. If the commit is new (different from `/home/vortex/krikora/.deployed_commit`), it:
  1. copies `backend/app`, `requirements.txt`, `data/manifests` and `data/app_release.json` from the new commit,
  2. installs packages with `uv` if `requirements.txt` changed,
  3. restarts `krikora-api`,
  4. checks `http://127.0.0.1:8000/api/v1/health` for up to 25 s,
  5. keeps the new copy on success; on failure it puts the previous copy back and restarts again.
  `.env`, `data/models`, `data/reports` and `data/releases/` are never overwritten by the updater.
- **Watchdog:** `krikora-watchdog.timer` every minute checks the local API. If it is down, it restarts `krikora-api`. It also checks the public URL from `public_url.txt`, and restarts the tunnel unit (`krikora-ngrok.service`) after 3 failed checks in a row.

Logs and manual run on the laptop:

```bash
journalctl -u krikora-update -n 30 --no-pager     # auto update log
journalctl -u krikora-watchdog -n 30 --no-pager   # watchdog log
journalctl -u krikora-ngrok -n 30 --no-pager      # tunnel log
~/krikora/auto-update.sh                          # run the updater now (as vortex)
cat ~/krikora/.deployed_commit                    # deployed commit
```

Install or repair the auto-update units on the laptop (from the repo `scripts/server` folder):

```bash
bash install_auto_update.sh
bash install_ngrok.sh <authtoken> <domain>        # ngrok static-domain setup
```

## App release and in-app update

- The app checks `GET /api/v1/app/release` when it starts. If the server `version_code` is higher than the
  installed app and the APK is available, it offers "Update now": it downloads `GET /api/v1/app/download`,
  verifies `sha256`, and opens the Android installer (Android asks to allow installs from KRIKORA the first time).
- To publish a new app version:
  1. Bump `versionCode` and `versionName` in `android/app/build.gradle.kts`.
  2. Build the APK: from `android/` run `gradle :app:assembleDebug` (JDK 17, Android SDK).
  3. Copy `android/app/build/outputs/apk/debug/app-debug.apk` to the laptop as
     `/home/vortex/krikora/data/releases/krikora-latest.apk`.
  4. Update `data/app_release.json` (`version_code`, `version_name`, `sha256`, `size_bytes`, `notes`,
     `published_at`) and push. The auto-deploy loop ships it to the server.
- Current release: `v1.1.0` (version_code 2), file `KRIKORA-v1.1.0-debug.apk` in the project root.

## Useful commands (on the laptop, user `vortex`)

```bash
systemctl status krikora-api krikora-ngrok postgresql
sudo systemctl restart krikora-api          # after a backend code update
sudo journalctl -u krikora-api -f          # API log
```

## Limits

- The ngrok free plan has monthly request and traffic limits and gives one static domain. Check the ngrok dashboard.
- The laptop gets `192.168.1.2` by DHCP. Reserve that IP for the laptop in the router so it does not change.
- The APK is a debug build (signed with the debug key), not a Play Store release.
