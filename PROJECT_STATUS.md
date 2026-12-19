# PROJECT_STATUS

Last updated: 16 December 2026 (UTC), after the data expansion and Register session

## Session summary

Starting point: empty repository containing only `KRIKORA_Master_Development_Prompt.md`.

## Implemented and verified (executed locally)

### Data foundation (Milestones 0-4)
- **Source registry** (`data_sources`, `source_licenses`) seeded with 6 researched sources and licence decisions. Cricsheet and Cricsheet Register: APPROVED (ODC-By 1.0). OpenCricket API: RESTRICTED. ESPN scoreboard: REJECTED. Cricket Database: REVIEW_REQUIRED. KRIKORA community: APPROVED (internal, unverified).
- **Cricsheet JSON parser** (v1.3.0) handling innings, super overs, extras (wides, no-balls, byes, leg-byes, penalties), wickets, officials, registry people/venues, forfeited and declared innings.
- **Validation** with hard errors (rejected matches) and separate warnings (kept matches, recorded). Rules: delivery order, run/extras arithmetic, extras combinations, wicket limits, outcome consistency, uncommon-but-valid dismissals.
- **Transactional ingestion pipeline**: checksums, dedupe and resume, replace-on-change, batch commits, dry-run mode, per-file provenance (`source_files`), import run audit (`source_import_runs`), README catalogue manifest generation.
- **Entity resolution**: players keyed by stable Cricsheet ids, aliases recorded for name variations, never merging different ids with the same display name; teams, venues (with registry ids), competitions, seasons.
- **Coverage auditor**: snapshots by OVERALL, SOURCE, FORMAT, GENDER, COMPETITION, SEASON, COUNTRY (honestly NOT_AVAILABLE: source has no country field). Gap detection: CATALOGUE_MISSING (archive README vs DB), MISSING_MATCH_NUMBER (league seasons), DATE_GAP (league seasons > 30 days), NO_BALL_BY_BALL. Exports JSON + CSV to `data/reports/`.
- **Jobs**: `daily_incremental`, `weekly_gap_audit`, `monthly_integrity_audit`, `full_rescan`, `retry_failed`, archive `refresh` with dry-run. All idempotent.
- **Real import executed**: 14 archives imported in two runs: first tests, ODIs, T20s, IPL (11,378 matches, 5,160,248 deliveries, 0 rejected, 735 warnings), then BBL, WBBL, PSL, CPL, WPL, English T20 Blast, ILT20, MLC, LPL, BPL (run 2: 4,570 matches, 1,059,214 deliveries, 0 rejected, 191 warnings). Total 15,948 matches, 6,219,462 deliveries, 11,367 players, 248 teams, 402 venues, 1,054 competitions. Coverage audit and integrity audit executed: healthy (`data/reports/integrity_audit.json`, 0 mismatches).
- **Cricsheet Register ingested** (`python -m engine.cli register`, module `data-engine/engine/ingestion/register.py`): matches existing entities by Cricsheet id only; 11,367 players enriched with external identifiers, 402 venues enriched, 3,730 name aliases added, 7,696 unmatched register people not created. Provenance in `source_files` and run type `REGISTER` (run 4). Register has no batting/bowling styles or roles.

### Statistics engine and backend (Milestones 5-6, 8-9)
- Pure cricket engine (`app/statistics/engine.py`): legal-ball arithmetic, over notation, strike rate, average, economy, bowling SR, maidens, bowling/batting cards, fall of wickets, partnerships, dot balls, milestone counts, result text. Tested.
- Query services: match list/match centre (scorecards computed from deliveries), player profiles and stats with splits (format, opponent, venue, season, competition), comparisons, team profiles and head-to-head, venue profiles, competition seasons, standings with NRR, leaders (incl. phase leaders from deliveries), matchups (batter vs bowler), records, unified search with aliases, coverage, data sources, import runs.
- **FastAPI app** (`/api/v1`): 40+ endpoints, pagination, filters, consistent error shape, validation (422), in-process TTL cache with `X-Cache`, per-client rate limiting, security headers, CORS, OpenAPI docs, admin token for moderation.
- **Community scoring**: create match with one-time scorer key (hashed at rest), idempotent delivery entry (`client_event_id`), server-assigned over/ball with wide/no-ball handling, corrections that void and revise (never overwrite) with audit trail, publish, complete, abuse report, admin moderation. Separate `community_matches` / `community_score_events` tables, labelled `COMMUNITY_UNVERIFIED`.
- **Live gate**: zero-cost/legal evaluation recorded; professional live scoring disabled; `LiveMatchProvider` interface and `DisabledLiveProvider` in place; honest messages from API.
- **Intelligence**: deterministic match and player insights with evidence, sample size and rule; structured question layer mapping to predefined parameterised queries with honest refusal; T20 chase win-probability model (logistic regression) trained with time-based split: accuracy 0.7333 vs 0.6451 baseline, ROC AUC 0.8149, Brier 0.1744 vs 0.3549; calibration bins recorded.

### Tests and checks
- `python -m pytest`: **45 passed** (42 earlier plus 3 register ingestion tests: matched-only enrichment, idempotency, dry-run).
- Live API smoke check `python scripts/smoke_api.py` against PostgreSQL on 127.0.0.1:8000: **10/10 passed** (health, US 11378 matches; chase prediction 28.4% for 95/3 chasing 181 after 11 overs; structured query "Best death-over bowlers in T20" → SL Malinga; live disabled; freshness label; matches list; match detail with 218 deliveries; IPL 2024 standings 10 rows; search; community list).
- Fixed a deployment trap: an earlier uvicorn process kept an old predictor module in memory and returned 500 on `/intelligence/predict/chase`. After restarting the server the endpoint works. The fix is operational (restart after code changes), not a code change.
- Android static check `python scripts/check_android_sources.py`: 28 Kotlin files, balanced syntax blocks, all app-internal imports resolve, `viewModelScope` imports present. This is not a compile.

### Android (Milestone 7, BUILT AND INSTALLED ON PHONE, UI NOT VERIFIED BY TESTS)
- Native Kotlin/Compose project source under `android/` (single `:app` module, 28 Kotlin files): Material 3 dark-first theme, bottom navigation (Home, Matches, Explore, Statistics, Profile), Home (freshness, coverage summary, live-disabled card, latest matches), Matches (filters, sort, paging), Match Centre (innings selector, batting/bowling cards, fall of wickets, partnerships, match info, data provenance, Manhattan chart from deliveries loaded on request), Explore (global search + browse players/teams/competitions), Player (follow, career by format, filtered stats, splits, recent form, coverage note), Team (follow, record, contributors, head-to-head, recent matches), Competition (seasons, points table/NRR or honest reason), Statistics (leaders with format/gender/phase filters, two-player compare), Records, Coverage, Community list + unverified scorecard, Profile (theme, server URL, offline sync, followed lists, licences, disclaimer).
- Infrastructure: Retrofit + kotlinx.serialization, Room offline cache with cache-fallback and offline banner, DataStore preferences, WorkManager periodic sync (6 h) + one-time sync, manual `AppContainer` DI.
- **Built** with portable JDK 17, Gradle 8.9 and Android SDK 35 (installed under `C:\Users\Gaurav\AppData\Local\KrikoraBuild` and `...\AppData\Local\Android\Sdk`). Fixed one compile error (`innings.totalRuns` -> `innings.total_runs` in `Common.kt`) and changed the default API URL to the LAN address (`http://192.168.1.9:8000/`). APK: `KRIKORA-debug.apk` in the project root (12,225,199 bytes).
- User installed the APK on the phone. No device was connected by USB (`adb devices` is empty), so the app screens, offline cache, loading/error states, themes and accessibility have **not** been verified by tests or automation. No Android tests exist.
- API is live on the internet at `https://boat-pregnancy-style-scanners.trycloudflare.com` (free Cloudflare tunnel to the laptop; Profile -> Server if the address changes).
- **Intelligence screen added** (Home -> Cricket Intelligence): example questions and free-text question box (POST /intelligence/query), grounded answers with intent label and notes, leader tables with player links, player comparison card, honest "not supported" view with supported question list, and T20 chase estimate form (target, score, overs, wickets, overs limit) showing probability, confidence, required rate, model version, disclosure and limitations.
- **Community scoring entry UI added**: Community list -> New match form (title, venue, teams, optional squads, overs, scorer name); API returns a one-time scorer key that is stored only on the device (DataStore). Match detail now has scorer key unlock/lock, ball-by-ball entry (innings, batter, bowler, non-striker, 0-6 runs, extras with runs, wicket kind and player out, idempotent client event id, squad name note), recent-ball list, tap-to-correct editor (reason required; server voids old ball and keeps audit trail), publish match, and complete match with winner and result text. API error messages are shown to the user (parsed from the error body).
- Rebuilt after these screens: `:app:assembleDebug` BUILD SUCCESSFUL in 2m 36s. `KRIKORA-debug.apk` in the project root replaced with the new build. UI behaviour on a device is not verified by tests (no phone on USB; no Android tests).

### Documentation and repository files
- Docs written: `docs/ARCHITECTURE.md`, `DATA_SOURCES.md`, `DATA_LICENSES.md`, `DATA_COVERAGE.md`, `STATISTICS_METHODOLOGY.md`, `LIVE_DATA_DECISION.md`, `API.md`, `WINDOWS_SETUP.md`, `ROADMAP.md`, plus `README.md`, `PROJECT_STATUS.md`, `android/README_ANDROID.md`.
- Root files: `.env.example`, `.gitignore`, `requirements.txt`, `docker-compose.yml`, `pytest.ini`.
- `database/migrations/0001_initial.sql` generated from the SQLAlchemy models (24 tables, PostgreSQL DDL) by `scripts/generate_migration.py`. It was generated, not applied to a fresh database.
- Scripts: `scripts/setup.ps1`, `start_api.ps1`, `run_tests.ps1`, `schedule_jobs.ps1` (registers/removes three Windows scheduled tasks), `smoke_api.py`, `check_android_sources.py`, `generate_migration.py`, `enrich_manifests.py`. PowerShell scripts were not executed on this machine; the equivalent Python commands were.

## Follow-up session: full archive, country filters (16 Dec 2026)
- Imported Cricsheet `all_json.zip` (full archive, 23,560 listed): 7,657 new matches, 5,657,574 new deliveries, 0 rejected, 613 warnings, run 5, 1,821.6 s. Totals: 23,605 matches, 11,877,036 deliveries, 15,688 players, 406 teams, 550 venues, 1,136 competitions. Formats: T20I 14,728, ODI 3,268, multi-day 2,260, other one-day 2,097, Test 932, other T20 320. Adds County Championship (1,483), One-Day Cup (England 887, Australia 127), The Hundred, SA20, women's domestic and associate matches. `DEFAULT_ARCHIVES` is now `["all_json.zip"]`.
- Coverage re-audited: 23,605 matches, 2001-12-19 to 2026-12-14, `GAPS_IDENTIFIED`, 171 gaps (107 match number, 64 date gap) inside league/domestic seasons. Integrity audit healthy (0 mismatches). Freshness label: "Historical data verified through: 14 December 2026".
- Register re-ingested (run 6): 15,688 players matched (4,321 newly enriched), 550 venues matched (148 enriched), 1,041 aliases added.
- New enrichment `data-engine/engine/enrichment/countries.py` (CLI `python -m engine.cli enrich-countries`): fills venue country from GeoNames `cities15000` (CC BY 4.0) plus a curated cricket venue/city table. Result: 550/550 venues mapped, 90 countries, 1,136 competitions and 110 international teams get country. `docs/DATA_SOURCES.md` documents GeoNames (APPROVED), Wikidata (APPROVED for future player country/DOB via `key_cricinfo` = P2697), cricketdata R player_meta and Kaggle mirror (rejected/not needed).
- Backend: `/api/v1/matches?country=...` filter; `/api/v1/matches/options` returns formats (code, label, count) and countries (name, count); match summary includes `country` and `venue.country`.
- Android Matches screen: format chips loaded from `/matches/options` (Test, ODI, T20I, T20 other, Multi-day, One-day other) and country chips (all countries with match counts), plus existing gender chips, sort and paging. Checked with `python scripts/check_android_sources.py`; `:app:assembleDebug` BUILD SUCCESSFUL in 2m 28s (build8.log). APK replaced: `KRIKORA-debug.apk` (12,487,918 bytes). UI not verified on a device.
- Tests: `python -m pytest` 46 passed (new test for country filter and options endpoint). Smoke `python scripts/smoke_api.py`: 10/10 PASS on live API (23,605 matches).
- API restarted and live on port 8000 with the new endpoints.

## Follow-up session: Wikidata enrichment, profile photo and icons (16 Dec 2026)
- Wikidata player enrichment (`data-engine/engine/enrichment/wikidata.py`, CLI `python -m engine.cli enrich-wikidata [--dry-run] [--limit N]`): joins `identifier_sources["key_cricinfo"]` to Wikidata P2697 in batches of 300 (53 batches, 0 errors, run 7, 294 s). 15,666 players have a cricinfo key; 7,974 match a Wikidata item. Filled only where the value exists and never overwrites: country 5,865 (P1532 then P27), date of birth 7,785 (P569, day precision or better), full name 7,960 (English label), photo 1,448 (P18, Wikimedia Commons thumbnail with author + licence credit stored from the Commons API). New columns `players.full_name`, `players.photo_url`, `players.photo_credit`; migration `database/migrations/0002_player_wikidata_fields.sql` applied to PostgreSQL.
- API: player summary/profile now returns `full_name`, `date_of_birth`, `photo_url`, `photo_credit` (plus existing `country`). Verified live: player 130 (V Kohli) returns full_name Virat Kohli, country India, date_of_birth 1988-11-05 and a Commons photo with credit. `seed-sources` run (8 sources now: cricsheet, cricsheet_register, geonames, wikidata, community, opencricket, espn, cricketdatabase).
- Android: new `ui/Visuals.kt` (`flagEmoji`, `IconBadge`, `CountryLabel`, `RemoteImage`, `PlayerAvatar`). Player profile shows photo (or initials), full name as title, country with flag, date of birth, Wikidata source note and photo credit; Explore player rows show photo when present; competition lists show a trophy icon; team rows show country flag. `ApiModels.kt` adds the new player fields.
- Rebuilt APK: `:app:assembleDebug` BUILD SUCCESSFUL in 3m 9s (build9.log). `KRIKORA-debug.apk` replaced (12,489,323 bytes). UI not verified on a device.
- Tests: `python -m pytest` 48 passed (2 new Wikidata enrichment tests with stubbed fetchers: fill-only-existing, idempotency, dry-run, limit). Smoke `python scripts/smoke_api.py`: 10/10 PASS. API restarted and live on port 8000.
- Docs updated: README, DATA_SOURCES.md, DATA_LICENSES.md (Commons photo licences), DATA_COVERAGE.md, API.md, android/README_ANDROID.md.

## Visual refresh (16 Dec 2026, later)
- Installed design skills for the agent: design-taste-frontend (Leonxlnx/taste-skill), emilkowalski/skills (emil-design-eng), ui-ux-pro-max, impeccable, gsap-skills, threejs-skills, MengTo/Skills and ThreeUI (in `~/.claude/skills`, `~/.agents/skills`).
- New "floodlit scorebook" look: deep pitch-green + electric lime + chalk palette, Bebas Neue display font and Barlow body font (OFL, bundled in `res/font`), 48/34/28 sp display scale.
- Shared components: accent bar in screen headers, cards with hairline border and 20 dp radius, scoreboard-style match cards (large innings scores, lime format tag, outcome bar), lime selected filter pills, display-font stat tiles, styled buttons.
- Bottom navigation: lime indicator, bold selected label.
- Home: gradient hero card with large KRIKORA wordmark, live match and gap counts, archive date; quick cards with vector icons.
- Replaced trophy emoji badges with vector drawables (`ic_cricket`, `ic_trophy`, `ic_chart`, `ic_compass`, `ic_spark`).
- Rebuilt APK (build11.log, BUILD SUCCESSFUL, 1m 54s); `KRIKORA-debug.apk` replaced. UI not viewed on a device.

## Follow-up session: historical scorecards 1980 onward (16 Dec 2026)
- Research: Cricsheet starts in December 2001 (`cricsheet.org/coverage`), so it cannot supply 1980-2001. Chosen source: community dataset by Bhuvanesh Prasad (Kaggle, mirrored on Hugging Face): men's ODI and Test scorecards 1971/1877-2023/2024, declared Apache 2.0, scorecards compiled from public cricket records (ESPNcricinfo). Downloaded to `data/raw/historical/{odi,test}/`. Women's, T20 and pre-2002 domestic matches are not in this source and remain unavailable from approved free sources.
- New source `historical_scorecards` in the registry (9 sources now). New importer `data-engine/engine/ingestion/historical.py` and CLI `python -m engine.cli import-historical [--dry-run] [--limit N]`. It imports rows from 1980-01-01 only, skips any match id already stored from Cricsheet, stores scorecard-only matches (`SCORECARD_ONLY`, `has_ball_by_ball = false`): match, innings, batting, bowling, partnerships, wicket rows from the FOW card, competitions, seasons, venues, teams.
- Players are matched to existing Cricsheet/Wikidata players by ESPNcricinfo id (`players_info.player_object_id` = `key_cricinfo`), never by name. First import attempt mapped the wrong id column and was fully rolled back (35 wrongly touched players restored, duplicates removed); final run 9: 3,192 matches (2,325 ODI, 867 Test), 941 new players, 1,354 existing players enriched (fill-only: DOB, full name, batting/bowling style, country if empty), 7,709 innings, 70,625 batting innings, 43,939 bowling innings, 63,064 partnerships, 59,153 wicket rows, 10 warnings, 0 errors, 186.6 s.
- Coverage of the new matches: 2,409 from 1980-2001-12-18 (1,699 ODI, 710 Test) and 783 Cricsheet gaps after 2001 (626 ODI, 157 Test), including the 2001-12-14 and 2001-12-18 Tests Cricsheet lists as missing. Last historical match: 2023-11-10 (ODI), 2023-06-14 (Test).
- Totals: 26,797 matches; 23,605 with ball-by-ball + 3,192 scorecard-only; 16,629 players; 407 teams; 731 venues; 1,747 competitions. Formats: Test 1,799, ODI 5,593, T20 14,728, IT20 320, MDM 2,260, ODM 2,097. Earliest match 1980-01-04.
- Backend: `get_match` now builds the scorecard payload from stored innings rows when a match has no deliveries, with a clear scorecard-only limitation text. Coverage auditor does not raise `NO_BALL_BY_BALL` gaps for the scorecard-only source; integrity audit skips delivery-vs-total checks for matches without ball-by-ball. Performance indexes added on unindexed foreign keys (`database/migrations/0003_performance_indexes.sql`, model `__table_args__`), which also makes player delete/merge fast.
- Coverage audit re-run: 26,797 matches, 1980-01-04 to 2026-12-14, 23,605 with scorecard (ball-by-ball) + 3,192 scorecard-only partial, 171 Cricsheet league gaps unchanged. Integrity audit healthy (0 mismatches).
- Preview footer/source note updated; extras line shows a total without a breakdown when types are unknown. Preview reloaded from disk after the edit.
- Tests: `python -m pytest` 49 passed. API restarted on port 8000; health reports 26,797 matches / 16,629 players / 9 sources. Spot checks: 1980 Sydney Test (id 25937) full scorecard; Kapil Dev (id 18418) 1980-1994 stats; Sachin Tendulkar merged into existing player 1065 (860 batting innings, 36,691 runs) with no duplicate.
- Docs updated: README, `docs/DATA_SOURCES.md`, `docs/DATA_COVERAGE.md`. Android app code not changed and not rebuilt; UI not verified on a phone.

## Not implemented / known limitations
- Android UI verification by tests and Android tests. Intelligence and community scoring screens are built but not yet checked on a device.
- Windows Task Scheduler tasks are not registered on this machine; `scripts/schedule_jobs.ps1` is provided and untested here.
- Player full names, batting/bowling styles and playing roles stay null: the Cricsheet Register is now ingested but has identifiers and name variations only, not styles or roles.
- Bowler type (pace/spin) is not in the source: pace/spin splits are not offered; the query layer refuses such questions honestly.
- Home/away splits are unavailable (no country metadata in the source).
- Historical data covers the full Cricsheet archive `all_json.zip`: 23,605 matches, 11.88 million deliveries (all formats and competitions Cricsheet publishes). Cricsheet withholds Afghanistan men and Afghanistan Premier League matches; some domestic competitions (for example Ranji Trophy) are not published by Cricsheet. See DATA_COVERAGE.md.
- Country is host country derived from the venue city (GeoNames + curated table), not a Cricsheet field. Home/away splits remain unavailable.
- Player full names, styles, roles and dates of birth still stay null; Wikidata enrichment is approved but not implemented.
- Android Matches screen country/format filters are built but not verified on a phone.
- NO tests for the Android app (cannot run).
- No backup automation script executed (procedure documented in WINDOWS_SETUP.md).
- `docker-compose.yml` provided for PostgreSQL only; native PostgreSQL is the tested path.
- Standings use fixed 2/1/0 points and do not adjust Duckworth-Lewis targets for NRR.
- Leaderboards do not fill `high_score_not_out` for every row (player stats and records do).

## Expansion session results (17 Dec 2026)

- Backend: 42 new routes for the 15 expansion features, all live-verified. Full test suite: **95 passed** (`PYTHONPATH="backend;data-engine" python -m pytest -q -p no:warnings`).
- New tables on the live database: `dream_teams`, `dream_team_players`, `user_favorites`, `user_challenge_attempts`.
- Android: new DTO file `ExpansionModels.kt`, 50 API methods, `ExpansionRepository`, and 17 new screens (hub + 15 features + DNA compare). Routed from a new Home card "Cricket Universe" and from the Player screen ("Player DNA profile").
- Android build: see the session report for the `:app:assembleDebug` result. The app has **not** been run on a device.
- Prediction Arena: `BLOCKED_BY_DATA` (no licensed fixtures source). Shown honestly in the app.
- Docs: updated `API.md`, `STATISTICS_METHODOLOGY.md`, `IMPLEMENTATION_MATRIX.md`, `PROJECT_STATUS.md`, `CHANGELOG.md`; added `FEATURE_ARCHITECTURE.md`, `DATABASE_ARCHITECTURE.md`, `DATA_COVERAGE_REPORT.md`, `DATA_SOURCE_REGISTER.md`, `KNOWN_LIMITATIONS.md`, `NEXT_STEPS.md`.
- Honest limits: no ball-by-ball before 2002; venue coordinates absent; 0 published community matches so leaderboards are empty; Android UI unverified.

## Next exact tasks
1. Install the new `KRIKORA-debug.apk` on the phone and verify the new screens: Intelligence (examples, question, chase estimate), community create match, ball entry, correction, publish, complete. Check loading/error states, offline cache, light/dark themes and font scaling. Add Android tests.
2. Check the register/archive refresh job (`daily_incremental`) once with the expanded archive list.
3. Import remaining Cricsheet archives (county, multi-day domestic, other women's domestic, associate events) with the same pipeline.
4. Run `scripts/setup.ps1` once on a clean machine and register the scheduled tasks with `scripts/schedule_jobs.ps1`; test backup/restore; apply the migration on a fresh database.
5. Optional: DuckDB/Parquet export job; fix remaining API gaps (Duckworth-Lewis NRR, leaderboard highest-score fields).
