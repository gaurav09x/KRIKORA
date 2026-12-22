# KRIKORA SERVER (old laptop)

The KRIKORA API runs permanently on the old Ubuntu laptop (host `vortex`, LAN IP `192.168.1.2`).

## Addresses

| Link | Use |
|---|---|
| `http://192.168.1.2:8000` | LAN address (same Wi-Fi as the laptop). Stable. |
| cloudflared quick tunnel URL | Public HTTPS address. **Changes when the laptop restarts or cloudflared restarts.** Find the current one with the command below. |

Find the current public URL on the laptop:

```bash
journalctl -u krikora-tunnel -n 200 --no-pager | grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' | tail -1
```

## What is installed

- Project copy: `/home/vortex/krikora` (backend code, `data/models`, `data/reports`, `data/manifests`, `.env` with the API keys, mode 600).
- GitHub source clone: `/home/vortex/krikora-src` (public repo `gaurav09x/KRIKORA`, branch `main`).
- Python 3.11 venv: `/home/vortex/krikora/.venv` (installed with `uv`).
- PostgreSQL 18: database `krikora` restored from the Windows PC (26,797 matches). User `postgres`, password in `.env` / default.
- systemd units:
  - `krikora-api.service` — uvicorn on `0.0.0.0:8000`, user `vortex`, `Restart=always`. Enabled at boot.
  - `krikora-tunnel.service` — cloudflared quick tunnel to `http://127.0.0.1:8000`, `Restart=always`. Enabled at boot.
  - `krikora-update.timer` — runs `auto-update.sh` every minute. Enabled at boot.
  - `krikora-watchdog.timer` — runs `watchdog.sh` every minute. Enabled at boot.
  - `postgresql.service` — enabled at boot.
- Lid close does not suspend: `/etc/systemd/logind.conf.d/99-krikora.conf` sets `HandleLidSwitch=ignore`.
- UFW: port 8000 allowed only from `192.168.1.0/24`; port 22 allowed.

## Auto update (if something changed)

Flow: change code on the Windows PC -> PC task commits and pushes `main` -> laptop pulls and restarts safely.

- **Windows PC:** a hidden logon loop (`scripts/auto_deploy_loop.vbs`, started at logon by the `KRIKORA Auto Deploy` value in `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`) runs `scripts/auto_deploy.ps1` every 2 minutes. If `backend/app`, `requirements.txt` or `data/manifests` changed, it commits and pushes to GitHub `main`. Log: `logs/auto_deploy.log`. To stop it: remove that Run value and end `wscript.exe` in Task Manager. To run it now: `powershell -ExecutionPolicy Bypass -File scripts/auto_deploy.ps1`.
- **Old laptop:** `krikora-update.timer` runs `/home/vortex/krikora/auto-update.sh` every minute. It fetches GitHub `main`. If the commit is new (different from `/home/vortex/krikora/.deployed_commit`), it:
  1. copies `backend/app`, `requirements.txt` and `data/manifests` from the new commit,
  2. installs packages with `uv` if `requirements.txt` changed,
  3. restarts `krikora-api`,
  4. checks `http://127.0.0.1:8000/api/v1/health` for up to 25 s,
  5. keeps the new copy on success; on failure it puts the previous copy back and restarts again.
  `.env` and `data/models`, `data/reports` are never overwritten by the updater.
- **Watchdog:** `krikora-watchdog.timer` every minute checks the local API. If it is down, it restarts `krikora-api`. It also checks the public tunnel link from the laptop, and restarts `krikora-tunnel` after 3 failed checks in a row.

Logs and manual run on the laptop:

```bash
journalctl -u krikora-update -n 30 --no-pager     # auto update log
journalctl -u krikora-watchdog -n 30 --no-pager   # watchdog log
~/krikora/auto-update.sh                          # run the updater now (as vortex)
cat ~/krikora/.deployed_commit                    # deployed commit
```

Install or repair the auto-update units on the laptop (from the repo `scripts/server` folder):

```bash
bash install_auto_update.sh
```

## Useful commands (on the laptop, user `vortex`)

```bash
systemctl status krikora-api krikora-tunnel postgresql
sudo systemctl restart krikora-api          # after a backend code update
sudo journalctl -u krikora-api -f          # API log
```

## Limits

- The free Cloudflare quick tunnel has no fixed name. For a fixed public URL, use a named Cloudflare tunnel (needs a domain on a Cloudflare account) or an ngrok free static domain (needs an account).
- The laptop gets `192.168.1.2` by DHCP. Reserve that IP for the laptop in the router so it does not change.
- The phone app default address is still the old tunnel. Set the new address in the app: Profile -> Server.
- Re-deploy after backend code changes: push to GitHub `main` (or let the auto deploy task do it), then wait up to 2 minutes.
