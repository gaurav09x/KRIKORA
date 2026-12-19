# ARCHITECTURE

## System overview

```
Cricsheet zip archives (ODC-By 1.0)
        │  engine.cli download / jobs.refresh_archives
        ▼
data-engine/engine/  ── parsers → validation → ingestion pipeline ──► PostgreSQL (primary) / SQLite (tests)
        │                         │
        │                         ├──► data/manifests/*.json  (catalogue parsed from archive README + metadata)
        │                         └──► data/reports/import_run_*.json
        ▼
coverage/auditor.py ──► coverage_snapshots, coverage_gaps, data/reports/coverage_* (JSON/CSV)
        ▼
backend/app (FastAPI) ── /api/v1/* ──► Android app (Kotlin, Compose, Room cache, WorkManager)
        │
        ├── statistics/engine.py  (pure cricket rules, shared by ingestion, API and tests)
        ├── services/*            (queries and aggregations)
        ├── intelligence/*        (deterministic insights, structured query, T20 chase model)
        └── services/community.py (community scoring, separate tables, audit trail)
```

## Key decisions

1. **PostgreSQL is the primary database** (`DATABASE_URL`), with SQLite supported for tests and zero-setup runs. Models use portable SQLAlchemy types (JSON columns, booleans, dates) so both dialects behave the same.
2. **Statistics are derived on demand from normalized records** (`deliveries`, `batting_innings`, `bowling_innings`, `innings`, `wickets`, `partnerships`) instead of stored pre-computed totals. This keeps every figure reproducible, avoids stale derived tables, and makes recalculation after corrections automatic. `batting_innings` and `bowling_innings` are intermediate per-innings records, also rebuilt from deliveries on every import.
3. **No duplicate implementations**: the data engine imports `app.models` and `app.statistics.engine`. The Android app talks only to the HTTP API and keeps no cricket logic.
4. **Ingestion is transactional and idempotent**: each match is identified by `(source_id, source_match_id)`; the file SHA-256 is the checksum. Same checksum → skip. Changed checksum → child rows and match replaced in one transaction. Archives are de-duplicated per file via `source_files`.
5. **Provenance is mandatory**: every match stores source, source match id, source file, checksum, source URL, licence reference, import time and verification status. Every source row stores licence, terms, permissions and review decision.
6. **Catalogue-based coverage**: archive `README.txt` files list every match the source includes. The auditor compares stored match ids with those catalogues, so "latest match date" is never confused with "complete through date".
7. **Validation separates errors from warnings**: impossible records are rejected and logged; unusual-but-valid cricket (for example a stumped dismissal off a wide) is kept with a warning.
8. **Live data is behind a gate**: provider interface + disabled provider; API reports the decision and evidence.
9. **Community data is isolated**: separate tables, separate endpoints, explicit `COMMUNITY_UNVERIFIED` label, scorer key hashed (SHA-256), corrections never overwrite history (void + revision + audit log).
10. **Intelligence is deterministic first**: insights are rules with evidence and sample size; the predictive model is a small logistic regression stored as plain parameters, with time-based train/test split, baseline comparison, calibration bins and explicit disclosure.
11. **Dependency injection on Android**: a small manual `AppContainer` instead of a DI framework to reduce build risk; libraries limited to AndroidX, Compose, Material 3, Navigation, Room, DataStore, WorkManager, Retrofit, kotlinx.serialization, OkHttp.

## Database tables

- Provenance: `data_sources`, `source_licenses`, `source_import_runs`, `source_files`
- Entities: `players`, `player_aliases`, `teams`, `team_aliases`, `venues`, `competitions`, `competition_seasons`
- Matches: `matches`, `match_results`, `innings`, `deliveries`, `wickets`, `batting_innings`, `bowling_innings`, `partnerships`
- Coverage: `coverage_snapshots`, `coverage_gaps`
- Community: `community_matches`, `community_score_events`
- Audit: `audit_logs`

Schema creation: `python -m engine.cli init-db` (SQLAlchemy metadata). A PostgreSQL DDL script is also at `database/migrations/0001_initial.sql`.

## Request flow and performance

- Match lists and match centre use indexed queries; a match centre computes cards from that match's deliveries only (fast, consistent with rules).
- Aggregations for leaders/records scan `batting_innings`/`bowling_innings`; phase statistics scan `deliveries` joined to `matches` filtered by format and over range.
- Read endpoints use an in-process TTL cache (`CACHE_TTL_SECONDS`, default 120 s) with `X-Cache: HIT|MISS`. Filtered match lists bypass the cache.
- Rate limiting: in-memory sliding window per client (default 240 requests/minute; 120/minute for community writes).

## Security

- No credentials or API keys in the Android app. The Android app holds only the API base URL.
- Admin operations need `X-Admin-Token` matching `ADMIN_TOKEN`; if unset, admin operations are refused.
- Scorer keys are random (24 bytes URL-safe) and stored only as SHA-256 hashes.
- `.env` is ignored by git; `.env.example` holds local defaults only.
- Input validation via Pydantic/FastAPI query constraints and explicit service checks.
- SQL is parameterised through SQLAlchemy; the structured query layer never accepts raw SQL or user-supplied identifiers.
