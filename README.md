# KRIKORA

**THE WORLD OF CRICKET. REIMAGINED.**

KRIKORA is a free, Android-first cricket intelligence platform: historical matches,
scorecards, players, teams, competitions, statistics, records, coverage reporting,
deterministic insights, a validated T20 chase model and an optional community-scoring
system that stays strictly separate from official data.

Nothing in KRIKORA is behind a paywall or subscription. No paid API is needed.

## Repository layout

```
backend/          FastAPI backend (app/) and tests (tests/)
data-engine/      Source registry, Cricsheet parser, validation, ingestion, coverage auditor, jobs, CLI
android/          Native Android app (Kotlin, Jetpack Compose, Material 3, Room, WorkManager, DataStore)
database/         SQL migration script (PostgreSQL) + schema notes
data/             Downloaded archives, manifests (source catalogues), reports, trained model
docs/             ARCHITECTURE, DATA_SOURCES, DATA_LICENSES, DATA_COVERAGE, STATISTICS_METHODOLOGY,
                  LIVE_DATA_DECISION, API, WINDOWS_SETUP, ROADMAP
scripts/          Windows setup/start/test/schedule scripts + migration generator + smoke checks
PROJECT_STATUS.md Honest status of what is built, tested and pending
```

## Quick start (Windows, local, zero cost)

Prerequisites: Python 3.11+, PostgreSQL 13+ (running locally), Node not required.
Android build needs Android Studio (JDK 17 + Android SDK), which is not needed to run the backend.

```powershell
# 1. Python dependencies
python -m pip install -r requirements.txt

# 2. Database (local PostgreSQL). Create the database once:
#    psql -U postgres -c "CREATE DATABASE krikora"
#    copy .env.example to .env and set DATABASE_URL if your password differs

# 3. Schema + source registry + data import + coverage audit
.\scripts\setup.ps1

# 4. Run the API
.\scripts\start_api.ps1
#    Open http://127.0.0.1:8000/docs for OpenAPI docs
```

Manual equivalent (Git Bash / any shell):

```bash
export PYTHONPATH="backend;data-engine"   # Windows (Git Bash / PowerShell). On Linux/macOS use a colon.
python -m engine.cli init-db
python -m engine.cli seed-sources
python -m engine.cli download --archives tests odis t20s ipl
python -m engine.cli import --paths data/raw/zips/tests_json.zip data/raw/zips/odis_json.zip data/raw/zips/t20s_json.zip data/raw/zips/ipl_json.zip
python -m engine.cli coverage
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Other useful commands:

```bash
python -m engine.cli import --paths data/raw/zips/ipl_json.zip --dry-run      # show what would change
python -m engine.cli job --name daily_incremental                              # refresh archives, import changes, audit coverage
python -m engine.cli job --name weekly_gap_audit                               # coverage + gap audit only
python -m engine.cli job --name monthly_integrity_audit                        # integrity audit + coverage
python -m engine.cli job --name refresh --dry-run                              # check for new archives without importing
python -m app.intelligence.predictor train                                     # train the T20 chase model
python -m pytest                                                               # run the test suite
```

## Current data (imported and verified on 16 December 2026)

| Item | Value |
|---|---|
| Matches stored | 26,797: Cricsheet 23,605 (ball-by-ball) + historical scorecards 3,192 (scorecard only, 1980 onward) |
| By format | Test 1,799, ODI 5,593, T20 14,728, other T20 320, multi-day 2,260, other one-day 2,097 |
| Deliveries (ball-by-ball) | 11,877,036 (Cricsheet matches only; historical scorecards have no ball-by-ball) |
| Players / teams / venues | 16,629 / 407 / 731 |
| Competitions (as named by the source) | 1,747 |
| Earliest / latest match date | 1980-01-04 / 2026-12-14 |
| Gender split | Male 21,991, Female 4,806 |
| Imports rejected | 0 (1,549 non-fatal warnings recorded) |
| Format/archive coverage | COMPLETE_FOR_KNOWN_SOURCE_CATALOGUE for all formats in the Cricsheet catalogue; historical scorecards are scorecard-only |
| Overall coverage | GAPS_IDENTIFIED (171 gaps: 107 missing league match numbers, 64 league date gaps) |
| Venue countries | 550 Cricsheet venues mapped (GeoNames CC BY 4.0 + curated cricket table); 181 new historical venues carry the host country from the dataset |
| Register enrichment | 15,688 players and 550 venues matched by Cricsheet id; 4,773 name aliases added |
| Wikidata enrichment | 7,974 player items matched: country 5,865, date of birth 7,785, full name 7,960, photo 1,448 (with Commons credit) |

See `docs/DATA_COVERAGE.md` for the full breakdown and limitations.

## Data attribution

Match data provided by **Cricsheet** (https://cricsheet.org), licensed under the
**Open Data Commons Attribution License 1.0** (https://opendatacommons.org/licenses/by/1-0/).
Historical scorecards (1980 onward, ODI and Test, no ball-by-ball) come from the community dataset by
Bhuvanesh Prasad on Kaggle / Hugging Face, declared **Apache 2.0**; the scorecards were compiled from
public cricket records (ESPNcricinfo).
KRIKORA displays these attributions in API responses, the preview and the Android app.

## Live scores

Professional live scoring is **disabled**. No source met the zero-cost, legal-redistribution
gate. The app and API say so honestly and never present stored matches as live.
Community scoring (clearly labelled `COMMUNITY_UNVERIFIED`) is available through the API and listed in the app.
See `docs/LIVE_DATA_DECISION.md`.

## Verification status

| Area | Status |
|---|---|
| Backend + data engine tests (`python -m pytest`) | 42 passed |
| Live API smoke check (`python scripts/smoke_api.py`) | 10 checks passed against PostgreSQL on 127.0.0.1:8000 |
| Data import + coverage + integrity audit | Executed on real Cricsheet archives, healthy |
| T20 chase model | Trained and served by the API (28.4% for 95/3 chasing 181 after 11 overs) |
| Android app (`android/`) | Source written (28 Kotlin files); **not compiled or run** — no JDK, Gradle or Android SDK on this machine. Static checks (balanced syntax blocks, imports, viewModelScope) pass. Open in Android Studio to build. |

See `PROJECT_STATUS.md` for details and limitations.

## Contributing

Pull requests are welcome. See `CONTRIBUTING.md` for how to start and run the tests.
Report security problems as described in `SECURITY.md`.

## Licence

Code is licensed under the **Apache License 2.0** (`LICENSE`).
Data licences and attribution are in `docs/DATA_LICENSES.md`.
