# DATABASE ARCHITECTURE

PostgreSQL, one database. Official match data, community data and user content stay in
separate table groups and are never mixed into one result table without a label.

## Table groups

### 1. Official cricket data (from Cricsheet archives and register)
- `players`, `player_aliases`, `player_identifiers`
- `teams`, `venues`, `competitions`
- `matches`, `innings`
- `deliveries`, `wickets`, `batting_innings`, `bowling_innings`
- `partnerships`, `fall_of_wickets` (derived tables built by pipeline jobs)
- coverage/audit tables used by `/coverage/*`

Current live counts (17 Dec 2026): 26,797 matches (23,605 with ball-by-ball),
16,629 players, 407 teams, 731 venues, 1,747 competitions. Dates 1980-01-04 to
2026-12-14.

### 2. Community data (separate, unverified)
- Community match, event, revision and audit tables created for community scoring.
- Kept apart from the official tables. The only bridge is a read-only leaderboard
  query in `community.community_leaderboards`, which labels its output
  `COMMUNITY_UNVERIFIED`.
- Current state: 1 unpublished community match, 0 published. Leaderboards are
  therefore empty.

### 3. User content tables (new in this milestone)
| Table | Columns (short) | Purpose |
|---|---|---|
| `dream_teams` | id, name, owner_key, format, era_from, era_to, country_filter, is_public, captain_player_id, vice_captain_player_id, created_at, updated_at | A saved Dream XI (user content) |
| `dream_team_players` | id, team_id, player_id, role, bowling_type, slot | Players in a Dream XI |
| `user_favorites` | id, owner_key, entity_type, entity_id, label, created_at | Favourites per owner key |
| `user_challenge_attempts` | id, owner_key, challenge_date, challenge_id, correct, answer_given, created_at | Daily challenge attempts |

These tables are created by the ORM models and were created on the live database.
`owner_key` is a local key ("local" in the app). There is no account system.

## Separation rules

- `record_type` on API payloads: `OFFICIAL`, `USER_CONTENT`, `COMMUNITY_UNVERIFIED`,
  `HYPOTHETICAL`, `HYPOTHETICAL_MODEL_INPUT`.
- Official record endpoints read only official tables.
- Community endpoints read only community tables.
- User content is deleted with the owner's action and never enters ranking queries.

## Migrations

No new migration file was generated in this session; the four new tables were
created from the ORM metadata on the live database. `scripts/generate_migration.py`
exists for generating migrations if a fresh database is built from Alembic.

## Caching

- Server: `app/core/cache.py` `cached_call` for read-only endpoints.
- Android: Room cache table (`cache_entities`) holds the last JSON for each read
  key, prefixed `x_` for expansion keys. Cache is evicted by the existing sync
  worker policy.
