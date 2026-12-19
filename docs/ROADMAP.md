# ROADMAP

Status legend: ✅ implemented and verified in this session · 🟡 implemented, not verified on this machine · ⏳ pending.

## Milestone 0 — Repository and architecture audit ✅
Empty repo found (only the master prompt). Created project structure, `PROJECT_STATUS.md`, `docs/ARCHITECTURE.md`, setup scripts, test configuration.

## Milestone 1 — Data-source research and licence review ✅
6 sources registered with licence decisions; Cricsheet approved under ODC-By 1.0; ingestion refuses non-approved sources. `docs/DATA_SOURCES.md`, `docs/DATA_LICENSES.md`.

## Milestone 2 — Historical coverage auditor ✅
Coverage snapshots (overall/source/format/gender/competition/season/country), catalogue comparison from archive README files, gap detection (catalogue missing, match-number holes, date gaps, missing ball-by-ball), JSON/CSV reports, API endpoints. Executed on real data.

## Milestone 3 — Historical ingestion engine ✅
Download, checksum, parse, validate, entity resolution, transactional import, idempotent re-runs, update-on-change, dry-run, provenance. Real import: 11,378 matches, 5,160,248 deliveries, 0 rejected.

## Milestone 4 — Incremental research and gap-filling ✅
Jobs: daily incremental (refresh + import changed archives + audit), weekly gap audit, monthly integrity audit, full rescan, retry_failed, refresh dry-run. Integrity audit healthy on real data. Scheduling script provided (not registered).

## Milestone 5 — Statistics engine ✅
Batting, bowling, partnerships, fall of wickets, phases, matchups, candidates for leaders and records. Pure rules tested with hand-calculated fixtures.

## Milestone 6 — Backend API ✅
FastAPI `/api/v1` with 40+ endpoints, filters, pagination, consistent errors, caching, rate limits, OpenAPI, coverage and source endpoints. Smoke-tested against PostgreSQL.

## Milestone 7 — Android application foundation 🟡
Kotlin/Compose project source: design system, navigation, Home, Matches, Match Centre, Explore/Search, Statistics Lab, Records, Coverage, Profile, Player/Team/Competition detail, Community list, Room cache, DataStore preferences, WorkManager sync, offline/error/loading states.
**Builds** with portable JDK 17 / Gradle 8.9 / Android SDK 35 (`:app:assembleDebug`, APK at `KRIKORA-debug.apk`) and is installed on the user's phone. **Not verified by UI tests**: no device/emulator automation was run from this machine; no Android tests yet. Intelligence screen and community scoring entry UI were added in the next session (rebuilt APK; not yet checked on the device).

## Milestone 8 — Advanced statistics and visualisations ✅ (API) / 🟡 (Android charts)
Statistics Lab filters, comparisons, records, phase leaders, Manhattan chart data via deliveries. Wagon wheel / pitch map / zones are honestly absent (no coordinates in source). Android charts are written but unverified.

## Milestone 9 — Intelligence and predictions ✅
Deterministic match/player insights with evidence and sample size; structured question layer with honest refusals; T20 chase logistic model trained and evaluated (accuracy 0.7333 vs 0.6451 baseline, ROC AUC 0.8149, calibration recorded).

## Milestone 10 — Live-score zero-cost decision ✅
Evaluated Cricsheet, OpenCricket API, ESPN scoreboard and commercial feeds. No zero-cost legal live source → live disabled honestly; provider interface ready. `docs/LIVE_DATA_DECISION.md`.

## Milestone 11 — Community scoring ✅
Create match, scorer key, ball-by-ball entry with idempotency, corrections with audit trail, publish, complete, abuse report, admin moderation. Separate tables and labels. Tested end-to-end via API.

## Milestone 12 — Quality and release preparation 🟡
42 backend tests pass; integrity audit healthy; security headers, rate limits, admin auth; docs complete. Pending: Android build/runtime verification, device testing, scheduler registration, backup restore trial.

## Backlog (after this session)
- Android: verify screens on the phone (including new Intelligence and community scoring screens).
- Android: accessibility audit with TalkBack, font scale tests, offline-state checks.
- Import remaining Cricsheet archives: county, multi-day domestic, other women's domestic, associate events.
- Optional DuckDB/Parquet export job for analytical workloads.
- Register scheduled jobs with `scripts/schedule_jobs.ps1`; test backup/restore; apply migration on a fresh DB.

## Done in the follow-up session (16 Dec 2026)
- Ported data set from 4 to 14 Cricsheet archives: added BBL, WBBL, PSL, CPL, WPL, English T20 Blast, ILT20, MLC, LPL, BPL. 4,570 new matches, 1,059,214 new deliveries, 0 rejected. Coverage re-audited and integrity audit healthy.
- Ingested the Cricsheet Register (`python -m engine.cli register`): external identifiers for 11,367 players and 402 venues, 3,730 name aliases. No styles/roles exist in the Register.
- `DEFAULT_ARCHIVES` in daily_incremental now covers all 14 archives.
- Android: added the Intelligence screen (structured questions, grounded answers, player comparison card, T20 chase estimate) and community scoring UI (create match, scorer key saved on device, ball-by-ball entry, correction with reason, publish, complete). Rebuilt APK; not yet checked on a device.

## Done in the next session (16 Dec 2026)
- Deep source research: full Cricsheet archive list, GeoNames (CC BY 4.0, approved), Wikidata (CC0, approved for future player country/DOB via Cricsheet `key_cricinfo` = Wikidata P2697), cricketdata `player_meta` (rejected: ESPN-derived), Kaggle mirror (not needed). See `docs/DATA_SOURCES.md`.
- Imported Cricsheet `all_json.zip`: 7,657 new matches, 5,657,574 deliveries, 0 rejected. Totals: 23,605 matches, 11.88M deliveries, including County Championship, English/Australian One-Day Cup, The Hundred, women's domestic competitions, multi-day and associate matches. Coverage and integrity audited; Register re-ingested.
- Country metadata: venue country filled from GeoNames + curated cricket table (550/550 venues, 90 countries). New API `/matches?country=` and `/matches/options`; Android Matches screen now has country and format filter chips (formats loaded from the API). APK rebuilt.
- Next: verify the Matches filters on the phone; register scheduled jobs; backup/restore test.

## Done in the next session (16 Dec 2026, later)
- Wikidata player enrichment: 7,974 players matched via Cricsheet `key_cricinfo` = Wikidata P2697. Filled only where values exist: country 5,865, date of birth 7,785, full name 7,960, photo 1,448 with Commons author/licence credit. Migration `0002_player_wikidata_fields.sql` applied.
- API player profile returns full_name, date_of_birth, photo_url, photo_credit.
- Android player profile: photo (or initials), full name, country flag, date of birth, photo credit; photo in Explore player rows; trophy icon for competitions/leagues; flags for team countries. Rebuilt APK.
- Tests: 48 passed; smoke 10/10 PASS. UI not verified on a phone yet.
