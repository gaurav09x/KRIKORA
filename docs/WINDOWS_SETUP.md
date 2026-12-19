# WINDOWS LOCAL SETUP

Target machine: Windows 11, Intel Core i5, 16 GB RAM, integrated graphics, SSD. No GPU, no paid cloud service, no Docker required.

## 1. Prerequisites
1. **Python 3.11+** (`python --version`). Install dependencies: `python -m pip install -r requirements.txt`
2. **PostgreSQL 13+** running locally as a Windows service (tested with PostgreSQL 18 on `localhost:5432`).
   Create the database once: `psql -U postgres -c "CREATE DATABASE krikora"`
3. **Android Studio** (optional, only for the Android app): includes JDK 17 and the Android SDK.

## 2. Configure environment
Copy `.env.example` to `.env` and adjust if needed:

```
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/krikora
ADMIN_TOKEN=
LIVE_PROVIDER=disabled
```

Defaults work when PostgreSQL uses user `postgres` / password `postgres` on port 5432. Never commit `.env`.

## 3. One-time setup (schema, sources search, data import, coverage)
```powershell
.\scripts\setup.ps1
```
This runs: `init-db` → `seed-sources` → `download` (tests, odis, t20s, ipl archives, about 68 MB) → `import` → `coverage` → optional predictor training (`-Train`).
The full import of 11,378 matches / 5.16 million deliveries took about 20 minutes on this class of machine.

## 4. Run the API
```powershell
.\scripts\start_api.ps1
```
Open http://127.0.0.1:8000/docs. The Android emulator reaches the host at `http://10.0.2.2:8000`; a real phone uses the PC's LAN address.

## 5. Tests
```powershell
.\scripts\run_tests.ps1      # python -m pytest
```
Expected: 42 passed (uses an isolated temporary SQLite database and synthetic fixtures labelled as synthetic).

## 6. Useful jobs
```powershell
$env:PYTHONPATH="backend;data-engine"
python -m engine.cli job --name refresh --dry-run        # check for new archives without importing
python -m engine.cli job --name daily_incremental        # download changed archives, import, audit coverage
python -m engine.cli job --name weekly_gap_audit         # coverage + gaps only
python -m engine.cli job --name monthly_integrity_audit  # integrity audit + coverage
python -m engine.cli import --paths data/raw/zips/ipl_json.zip --dry-run
python -m app.intelligence.predictor train               # train T20 chase model
```

### Scheduling (Windows Task Scheduler)
Register three tasks that run the commands above with the working folder set to the project and `PYTHONPATH=backend;data-engine`:
- Daily 06:00 — `python -m engine.cli job --name daily_incremental`
- Weekly Sunday 07:00 — `python -m engine.cli job --name weekly_gap_audit`
- Monthly day 1, 08:00 — `python -m engine.cli job --name monthly_integrity_audit`
A helper is provided: `.\scripts\schedule_jobs.ps1` (creates the tasks for the current user; remove them with `.\scripts\schedule_jobs.ps1 -Remove`). Tasks were not registered on this machine.

## 7. Backup and restore (PostgreSQL)
```powershell
# Backup
pg_dump -U postgres -h localhost -Fc -f backup_krikora.dump krikora
# Restore into an empty database
createdb -U postgres -h localhost krikora_restore
pg_restore -U postgres -h localhost -d krikora_restore backup_krikora.dump
```
Raw source archives can be re-downloaded at any time; the database is fully rebuildable from `data/raw/zips` with the import command (idempotent).

## 8. Docker (alternative to native PostgreSQL)
`docker compose up -d db` starts PostgreSQL 16 with database `krikora`, user `postgres`, password `postgres` on port 5432. Native PostgreSQL is the tested path on this machine.

## 9. Android app
See `android/README_ANDROID.md`. Open the `android/` folder in Android Studio and run the `app` configuration. This machine has no JDK/Android SDK, so the Android build has not been compiled or run here.

## Troubleshooting
- `source 'cricsheet' has status ...; only APPROVED sources can be ingested` → run `python -m engine.cli seed-sources`.
- `database not reachable` → check the PostgreSQL service and `.env`.
- API returns `503 UNAVAILABLE` from `/intelligence/predict/chase` → train the model (`python -m app.intelligence.predictor train`).
- Long import → it is resumable: re-running the same command skips files already imported by checksum.
