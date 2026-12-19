# IMPLEMENTATION_MATRIX

Status of every feature in the expansion brief, measured against the code that
actually runs. Updated at the end of the expansion session.

Status codes:

| Code | Meaning |
|---|---|
| COMPLETE_AND_VERIFIED | Implemented, tested, and checked against live data |
| IMPLEMENTED_BUT_UNVERIFIED | Implemented and tested by unit/API tests, but not seen in a running Android app |
| PARTIALLY_IMPLEMENTED | Some sub-features work, others are missing |
| UI_ONLY | Screen exists without real data |
| BACKEND_ONLY | API exists without an app screen |
| BLOCKED_BY_DATA | Source data cannot support it |
| BLOCKED_BY_LICENSE | Licence does not allow it |
| NOT_IMPLEMENTED | Not built |
| NOT_APPLICABLE | Excluded by the brief |

## Baseline before this session

| Area | Baseline |
|---|---|
| Backend | FastAPI, 40+ endpoints, PostgreSQL, 24 tables |
| Data | 26,797 matches (23,605 with ball-by-ball, 3,192 scorecard-only from 1980) |
| Tests | 58 passing (`python -m pytest`) |
| Android | 28 Kotlin files, APK built, never run on a device |
| Player styles | 2,004 of 16,629 players have a bowling style; 2,252 have a batting style |
| Venue countries | 721 of 731 venues mapped |

## Feature matrix

| # | Feature | Before | After | Evidence |
|---|---|---|---|---|
| 01 | Player DNA | PARTIALLY_IMPLEMENTED (profile, splits, 2-player compare) | IMPLEMENTED_BUT_UNVERIFIED | `/players/{id}/dna`, `/players/dna/compare`; `test_expansion.py`, `test_expansion_api.py`; `PlayerDnaScreen.kt` |
| 02 | What-If Simulator | NOT_IMPLEMENTED | IMPLEMENTED_BUT_UNVERIFIED | `/simulations/chase`, `/simulations/match`, `/simulations/tournament`, `/simulations/era`, `/simulations/model`; `SimulateScreen.kt` |
| 03 | Cricket Detective | PARTIALLY_IMPLEMENTED (fixed question list) | IMPLEMENTED_BUT_UNVERIFIED | `/investigations`, `/investigations/query` (body `key` + `params`); `DetectiveScreen.kt` |
| 04 | Rivalry Universe | PARTIALLY_IMPLEMENTED (team head-to-head) | IMPLEMENTED_BUT_UNVERIFIED | `/rivalries/teams`, `/rivalries/teams/{a}/{b}`, `/rivalries/players`; `RivalryScreen.kt` |
| 05 | Dream XI Builder | NOT_IMPLEMENTED | IMPLEMENTED_BUT_UNVERIFIED | `dream_teams`, `dream_team_players` tables; `/dream-teams` CRUD, compare, share; `DreamXiScreen.kt` |
| 06 | Records Explorer | PARTIALLY_IMPLEMENTED (static lists) | IMPLEMENTED_BUT_UNVERIFIED | `/records/options`, `/records/progression`, `/records/rarity`, `/records/longest-standing`, `/records/watch`; `RecordsExplorerScreen.kt` |
| 07 | Knowledge Universe | NOT_IMPLEMENTED | IMPLEMENTED_BUT_UNVERIFIED | `/knowledge/rules`, `/knowledge/rules/{slug}`, `/knowledge/field`, `/knowledge/bowling`, `/knowledge/batting`, `/knowledge/challenges`, `/knowledge/challenges/answer`; `KnowledgeScreen.kt` |
| 08 | Community Network | PARTIALLY_IMPLEMENTED (scoring, audit, moderation) | PARTIALLY_IMPLEMENTED | Leaderboard endpoint `/community/leaderboards` + `CommunityBoardsScreen.kt`; no community player profiles or organisations; leaderboard empty (0 published matches) |
| 09 | Stadium Universe | PARTIALLY_IMPLEMENTED (venue profile) | IMPLEMENTED_BUT_UNVERIFIED | `/venues/search`, `/venues/{id}/universe`, `/venues/compare`; `VenueUniverseScreen.kt` |
| 10 | Ball-by-Ball Archaeology | PARTIALLY_IMPLEMENTED (delivery timeline) | IMPLEMENTED_BUT_UNVERIFIED | `/innings/{id}/deliveries`, `/innings/{id}/turning-points`; `ArchaeologyScreen.kt` |
| 11 | Connections Graph | NOT_IMPLEMENTED | IMPLEMENTED_BUT_UNVERIFIED | `/graph`, `/graph/search`, `/graph/{entity_type}/{entity_id}`; `GraphScreen.kt` |
| 12 | Anomaly Hunter | NOT_IMPLEMENTED | IMPLEMENTED_BUT_UNVERIFIED | `/discoveries`; `DiscoveriesScreen.kt` |
| 13 | Global Cricket Atlas | NOT_IMPLEMENTED | IMPLEMENTED_BUT_UNVERIFIED | `/cricket-atlas`, `/cricket-atlas/{country}`; `AtlasScreen.kt` |
| 14 | Daily Discovery | NOT_IMPLEMENTED | IMPLEMENTED_BUT_UNVERIFIED | `/daily/briefing`, `/daily/challenge`, `/daily/challenge/answer`, `/daily/challenge/history`, `/favorites`, `/favorites/feed`, `/favorites/{id}`; `DailyScreen.kt` |
| 15 | Prediction Arena | NOT_IMPLEMENTED | BLOCKED_BY_DATA | No licensed fixtures source; `/predictions/status` returns `BLOCKED_BY_DATA` with the reason and rules; `/predictions/leaderboard` empty with note; `PredictionsScreen.kt` shows the status honestly |

Note: a companion mobile experience is an Android app only (no web UI). The workspace
has a static `preview/index.html` page from earlier work; it is not part of the app.

## Excluded by the brief

| Feature | Status |
|---|---|
| Cricket Time Machine | NOT_APPLICABLE — excluded by rule 13 |
| AI Cricket Analyst / LLM chatbot | NOT_APPLICABLE — excluded by rule 14 |
| Video streaming, highlights, replay | NOT_APPLICABLE — excluded by rule 12 |

## Cross-cutting requirements

| Requirement | Status |
|---|---|
| Shared statistics engine | COMPLETE_AND_VERIFIED — `app/statistics/engine.py` + `app/services/stats_queries.py` are the only aggregation path |
| Canonical metric definitions | COMPLETE_AND_VERIFIED — `app/services/insight_core.py` |
| Official / community / simulation / derived separation | COMPLETE_AND_VERIFIED — separate tables and `record_type` labels on every payload |
| Provenance on every payload | COMPLETE_AND_VERIFIED — `coverage` block on new endpoints |
| Versioned API | COMPLETE_AND_VERIFIED — `/api/v1` |
| Pagination, validation, caching, rate limit | COMPLETE_AND_VERIFIED — existing middleware reused |
| Backend tests | COMPLETE_AND_VERIFIED — `test_expansion.py` + `test_expansion_api.py`; suite 95 passed |
| Android UI for new features | IMPLEMENTED_BUT_UNVERIFIED — builds with `:app:assembleDebug`; not run on a device |
| Documentation | COMPLETE — API, methodology, architecture, database, coverage, sources, limits, next steps, status, changelog |
