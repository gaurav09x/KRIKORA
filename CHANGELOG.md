# CHANGELOG

## 28 Dec 2026 — Windows PC hosts the public API when the laptop is off

- The Windows PC now runs the API (`127.0.0.1:8000`) and the ngrok tunnel to the same public address
  `https://underdone-zealous-self.ngrok-free.dev`. The release download link and the in-app update work again
  while the old laptop is off.
- PC host loops are now windowless Python scripts: `scripts/host_pc.py` and `scripts/auto_deploy.py`, run with
  `runtime\venv\Scripts\pythonw.exe` (no console window, no flashing dialogs; uvicorn and ngrok start hidden).
  The PowerShell and VBScript loops are removed. A named mutex keeps one loop when boot and logon both start it.
- The PC yields the fixed ngrok address when the laptop already serves it. The laptop stays the main host.
- ngrok agent on the PC: `tools/ngrok-agent/ngrok.exe` with config `tools/ngrok-agent/ngrok.yml`.
- `docs/SERVER.md` now covers both hosts.
- Automatic handover both ways: `host_pc.ps1` now checks the laptop API on the LAN (`<host-ip>`). When
  it answers, the PC stops its `ngrok.exe` and the laptop tunnel takes the address back with no manual
  stop. When the laptop is off, the PC starts its tunnel again.
- The PC now uses its own Python runtime in `runtime/` (not in git) so the host can start at boot as SYSTEM.
- `scripts/install_host_task.ps1` registers the boot task `KRIKORA Host PC` (at startup, user SYSTEM, `pythonw.exe`) and updates the logon Run values.

## 22 Dec 2026 — Permanent server, auto update and in-app updates

### Server
- Fixed public HTTPS address: `https://underdone-zealous-self.ngrok-free.dev` (ngrok free static domain, `krikora-ngrok.service`). Cloudflared quick tunnel disabled.
- New endpoints `GET /api/v1/app/release` and `GET /api/v1/app/download` serve the APK for in-app updates.
- KRIKORA API now runs permanently on the old Ubuntu laptop (`<host-ip>`):
  PostgreSQL 18 with the full database, Python 3.11 venv, systemd services for
  the API and the tunnel, lid-close suspend off, UFW allows port 8000 on the LAN.
- Auto update: a hidden logon loop on the Windows PC (`scripts/auto_deploy.py`)
  commits and pushes deploy changes to GitHub `main` every 2 minutes. On the
  laptop `krikora-update.timer` pulls GitHub every minute, swaps in the new
  backend, restarts the API, checks `/api/v1/health` and rolls back on failure.
  `.env`, `data/models` and `data/reports` are never overwritten.
- Watchdog: `krikora-watchdog.timer` restarts `krikora-api` if the local API is
  down and restarts `krikora-tunnel` after 3 failed public checks.
- New endpoints `GET /api/v1/app/release` and `GET /api/v1/app/download`.

### Android app (v1.1.0)
- In-app update check on start: compares the installed version with the server
  release and offers to download and install a newer APK (Android asks for
  install confirmation and the install permission).
- `versionCode` 2, `versionName` 1.1.0. New default server address.

### Docs
- New `docs/SERVER.md` with server layout, auto-update flow and limits.

## 18 Dec 2026 — Home page live, upcoming and recent sections

### Backend (FastAPI)
- New `GET /api/v1/live/recent?days=7` — recently finished matches from the active
  provider (CricketData `ms=result`, SportMonks `Finished`), up to 100 rows,
  newest first inside each priority group.
- Every live, upcoming and recent match now has `category` and `priority`.
  Priority order is the same everywhere: international (10), league (20),
  domestic (30), other (40). Category is guessed from the series name.
  `/live/matches`, `/live/fixtures` and `/live/recent` sort by this order.
  `/live/fixtures` now accepts `days` (1 to 14).
- Verified live: 13 live matches (6 international first), 100 upcoming, 100 recent.

### Android app
- Home screen shows three new card sections in priority order: **Live now**
  (cards slide left on their own; drag pauses the motion), **Upcoming** and
  **Recent results**. Each section has category filter pills and a
  Show more / Show less switch that opens the full vertical list.
- `HomeViewModel` loads live matches, fixtures and recent results in parallel
  with the existing home data. `LiveMatch` has `category` and `priority`.
  New `liveRecent` API call, DTO and repository method. Live Scores screen still
  works with the same models.
- APK rebuilt as `KRIKORA-debug.apk`. Not tested on a phone (no adb device).

### Preview
- `scripts/build_full_preview.py` draws the same three sections on the preview
  Home page: auto-moving live card track, scrollable upcoming and recent card
  rows, per-section filters and Show more / Show less. Checked in the browser
  preview with live API data (no console errors).

## 18 Dec 2026 — CricketData live provider

### Backend (FastAPI)
- New `CricketDataLiveProvider` in `app/services/live.py`, selected with
  `LIVE_PROVIDER=cricketdata` and `CRICKETDATA_API_KEY` in the root `.env`.
  Upstream base is `https://api.cricapi.com/v1`. One `/cricScore` call returns
  live matches (`ms=live`, status not `Match starts at ...`), upcoming matches
  (next 7 days, max 100, sorted by start time) and recent results. The response
  is cached 60 s because the free plan allows 100 hits per day.
- `/api/v1/live/matches` and `/api/v1/live/fixtures` now return CricketData
  matches in the same match shape the app already uses: team names without the
  `[SHORT]` suffix, scores parsed from `t1s`/`t2s`, `starting_at` in UTC,
  series as `league`, CricketData UUID ids turned into stable positive integer
  ids (the Android model uses `Int`), and `venue` null because CricketData has
  no venue field. Errors name the active provider.
- `config.py`: new `cricketdata_api_key` setting. `.env.example` lists it.
  Tests clear `CRICKETDATA_API_KEY` and `scripts/smoke_api.py` accepts the
  `cricketdata` provider. The key is not written to `api_server.log`.
- Verified live: 13 live matches (for example Australia vs New Zealand Test,
  Sri Lanka Women vs Australia Women ODI, Bhutan vs Maldives) and 100 upcoming
  matches.

## 18 Dec 2026 — SportMonks live key active, live scores screen

### Backend (FastAPI)
- SportMonks key is now read from the project root `.env` (`LIVE_PROVIDER=sportmonks`,
  `SPORTMONKS_API_KEY`). `/api/v1/live/status` reports `enabled: true`.
- Fixed `_map_fixture` for the real SportMonks v2.0 response: runs come from the
  scoreboard `total` field; innings come from the scoreboard `S1`/`S2` value;
  `is_live` is true only when the status is a match in progress (SportMonks
  `live: true` only means the fixture is tracked, so it is not used for the flag).
  Venue now includes `country`. Team score rows match on `team_id`.
- Silenced `httpx` request logging in `live.py` so the SportMonks key (sent as a
  query parameter) is never written to the server log.
- Root `/` and `/api/v1/config/brand` now report `live_scoring_enabled` from the
  real provider state.
- Tests force `LIVE_PROVIDER=disabled` and an empty key so they never call a real
  live provider. `scripts/smoke_api.py` checks live endpoints honestly in both states.

### Android
- New Live Scores screen (`feature/live/LiveScreen.kt`, route `live`): shows live
  matches from `/live/matches` and upcoming fixtures for 7 days from
  `/live/fixtures`, with league, teams, scores, status, venue and refresh.
  When no match is live it says so and lists the upcoming fixtures.
- Home screen shows a "Live scores" card when the server has live scoring on,
  and taps through to the Live Scores screen. The old card remains when live is off.
- Live responses are not cached (a stale live score would be wrong).
- `LiveDisabledCard` now shows an ON state when live scoring is enabled
  (used on Coverage).

### Full app preview
- New `preview/full.html` (built by `scripts/build_full_preview.py` from
  `preview/index.html` + `preview/universe.html`): one phone frame with the core
  app (Home, Matches, Explore, Statistics, Profile, match/player/team/competition
  detail, Coverage, Community, Intelligence), the new Live Scores screen, and the
  15 Cricket Universe tools (new Home cards "Cricket Universe" and "Live scores").
  API host tries `<host-ip>:8000` first, then `127.0.0.1:8000`.

### Verified
- Live API against the real SportMonks key: `/live/status` enabled, `/live/fixtures`
  returned 9 Big Bash fixtures (18-24 Dec 2026), `/live/matches` returned 0 (no match
  was live at that time), `api_server.log` has no `api_token` lines.
- pytest `tests/test_api.py` + `tests/test_expansion_api.py`: 21 passed.

## 17 Dec 2026 — Full names, search by name, venue names, SportMonks live option

### Backend (FastAPI, PostgreSQL)
- Player names in feature payloads now use the stored full name (for example
  "Virat Kohli") and fall back to the short name only when no full name is
  stored. Changed `insight_core.player_names`, `stats_queries._player_names`,
  `analysis._player_names`, `records_service`, `matches`, `graph_service`,
  `intelligence`, `atlas`.
- Search by name: `GET /api/v1/players?q=` and `GET /api/v1/search?q=` rank exact
  and prefix full-name matches first, then players with more stored innings.
- Rivalry `by_venue` rows now include `venue_name` (no more "Venue #id").
- New `GET /api/v1/innings/search?q=<name>`: finds stored innings by player or
  team name, newest first, with match label, team and score.
- Live data: `SportmonksLiveProvider` in `app/services/live.py`. Set
  `LIVE_PROVIDER=sportmonks` and `SPORTMONKS_API_KEY` in `.env` (never in the
  app). `GET /api/v1/live/status`, `/live/matches`, `/live/fixtures` use it;
  answers are cached 15 s to protect the quota. Without a key the API stays
  honestly disabled with the reason.

### Android (Kotlin, Compose)
- ID text fields in the new screens are now name search fields (type a name,
  tap a result): Player DNA compare, Rivalry batter/bowler, Detective inputs,
  Dream XI player picker and team compare (pick saved teams), Archaeology
  innings picker, Daily favourites, Stadium Universe venue compare, Simulator
  era selections.
- Rivalry by-venue list shows the venue name; Dream XI "Team ID" labels removed.
- Shared `NameSearchField` and `playerHits/teamHits/venueHits/competitionHits`
  helpers in `ExpansionUi.kt`; `ExpansionRepository.searchNames` and
  `inningsSearch`.

### Preview
- `preview/universe.html` finds the DNA compare players and the archaeology
  innings by name search, shows full names, and drops ID labels.

## 17 Dec 2026 — Expansion milestone 12 (final)

### Backend (FastAPI, PostgreSQL)
- Added 42 expansion routes in `backend/app/api/v1/endpoints/insights.py` and
  `community/leaderboards`. Router order puts static paths before catalogue paths.
- Added services: `insight_core`, `player_dna`, `simulation`, `rivalry`,
  `records_advanced`, `detective`, `anomaly_hunter`, `dream_xi`, `knowledge`,
  `archaeology`, `venue_universe`, `atlas`, `graph_service`, `daily`,
  `prediction_arena`, and `community.community_leaderboards`.
- Added ORM tables `dream_teams`, `dream_team_players`, `user_favorites`,
  `user_challenge_attempts`; created on the live database.
- Simulation: empirical ball model, Monte Carlo with fixed seed 20261216, Wilson
  95% CI, `HYPOTHETICAL` label, 400 when fewer than 1,000 legal balls.
- Prediction Arena: status-only with `BLOCKED_BY_DATA` (no licensed fixtures source).
- Tests: added `backend/tests/test_expansion.py` and `test_expansion_api.py`.
  Full suite: 95 passed.

### Android (Kotlin, Compose)
- Added `core/network/ExpansionModels.kt` (DTOs for every expansion payload).
- Added 50 Retrofit methods to `core/network/KrikoraApi.kt`.
- Added `data/ExpansionRepository.kt`: API first, Room cache fallback for reads, no
  cache for simulation and answer writes.
- Added `feature/expansion/`: `HubScreen`, `PlayerDnaScreen` (+ compare),
  `SimulateScreen`, `DetectiveScreen`, `RivalryScreen`, `DreamXiScreen`,
  `RecordsExplorerScreen`, `KnowledgeScreen`, `CommunityBoardsScreen`,
  `VenueUniverseScreen`, `ArchaeologyScreen`, `GraphScreen`, `DiscoveriesScreen`,
  `AtlasScreen`, `DailyScreen`, `PredictionsScreen`, `ExpansionUi`.
- Navigation: 15 hub entries plus `dna/{id}` and `innings/{id}` routes. Home has a new
  "Cricket Universe" card. Player profile has a "Player DNA profile" button.
- Build: `:app:assembleDebug` result is recorded in the session report.

### Documentation
- Updated `docs/API.md`, `docs/STATISTICS_METHODOLOGY.md`, `PROJECT_STATUS.md`,
  `IMPLEMENTATION_MATRIX.md`.
- Added `docs/FEATURE_ARCHITECTURE.md`, `docs/DATABASE_ARCHITECTURE.md`,
  `docs/DATA_COVERAGE_REPORT.md`, `docs/DATA_SOURCE_REGISTER.md`,
  `docs/KNOWN_LIMITATIONS.md`, `docs/NEXT_STEPS.md`, `CHANGELOG.md`.

### Not done
- Android screens were not seen on a device (no device or emulator attached).
- No Android unit tests.
- Prediction Arena features are not open (no fixtures source).
