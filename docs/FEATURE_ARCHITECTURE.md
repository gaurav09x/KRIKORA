# FEATURE ARCHITECTURE

How the 15 expansion features are built, end to end.

## Layers

```
Android app (Kotlin / Compose)
  ui/KrikoraRoot.kt            routes: hub, simulate, detective, rivalry, dreamxi,
                               records, knowledge, community_boards, venues,
                               archaeology, graph, discoveries, atlas, daily,
                               predictions, dna/{id}, innings/{id}
  feature/expansion/*.kt       one screen + ViewModel per feature
  data/ExpansionRepository.kt  API first, Room cache fallback for reads
  core/network/KrikoraApi.kt   Retrofit interface
  core/network/ExpansionModels.kt  DTOs (all fields optional, unknown keys ignored)
        |
        v
FastAPI  /api/v1
  api/v1/endpoints/insights.py  all expansion routes (registered before catalog.py
                                so static paths win over catalogue paths)
  api/v1/endpoints/community.py community leaderboards route
  app/core/cache.py             cached_call wrapper used by read routes
        |
        v
Services
  insight_core.py     coverage block, provenance, metric definitions, canonical rates
  player_dna.py       DNA axes, compare, timeline, style matchups
  simulation.py       ball model, chase baseline, chase/innings/tournament/era
  rivalry.py          team head-to-head, player matchup
  records_advanced.py progression, rarity, longest standing, record watch
  detective.py        fixed investigation catalogue and runner
  anomaly_hunter.py   outlier discovery
  dream_xi.py         Dream XI CRUD, balance evaluation, compare, share
  knowledge.py        rules, field map, bowling/batting education, challenges
  archaeology.py      delivery explorer, turning points
  venue_universe.py   venue search, profile, compare
  atlas.py            country atlas and profile
  graph_service.py    overview, search, neighbours
  daily.py            briefing, challenge, favourites, feed
  prediction_arena.py status and leaderboard (status-only)
  community.py        community leaderboards
        |
        v
SQLAlchemy models  ->  PostgreSQL (official data, separate community tables,
                      user tables: dream_teams, dream_team_players, user_favorites,
                      user_challenge_attempts)
```

## Rules the code enforces

- **Static paths before parameterised paths.** `insights.router` is included before
  `catalog.router`, so `/records/progression`, `/venues/search`, `/graph/search`,
  `/dream-teams/compare` and `/favorites/feed` are matched first.
- **Every read payload states its record type and coverage.** Official data returns
  `OFFICIAL` (or the coverage block from `insight_core.coverage_block`). Dream XI
  evaluation returns `USER_CONTENT`. Community endpoints return
  `COMMUNITY_UNVERIFIED`. Simulation returns `HYPOTHETICAL`. A model input endpoint
  returns `HYPOTHETICAL_MODEL_INPUT`.
- **Simulation is closed-form about its assumptions.** Inputs are validated by
  Pydantic (target 1-600, wickets 0-10, overs limit 1-50). Monte Carlo uses a fixed
  seed and reports a Wilson 95% CI. `ball_model` raises 400 when the format has fewer
  than 1,000 legal balls.
- **User content is stored apart.** Dream XI, favourites and challenge attempts live
  in `dream_teams`, `dream_team_players`, `user_favorites`, `user_challenge_attempts`.
  They never join into official records.
- **No fabricated data.** Prediction Arena returns `BLOCKED_BY_DATA` with a reason
  instead of an empty arena. Upcoming fixtures return `available: false`.
- **Android reads degrade, writes do not.** `ExpansionRepository.cached` returns the
  last saved Room copy with `fromCache = true` on failure. Simulation and answer
  calls are never cached.

## Android screen map

| Route | Screen | Feature |
|---|---|---|
| `hub` | `HubScreen` | Menu of all 15 features (from Home card "Cricket Universe") |
| `dna/{id}` | `PlayerDnaScreen` | Player DNA (entry from Player screen) |
| `dna_compare` | `PlayerDnaCompareScreen` | DNA compare (2-4 player IDs) |
| `simulate` | `SimulateScreen` | Chase, innings, tournament, era tabs |
| `detective` | `DetectiveScreen` | Investigation picker + inputs + answer |
| `rivalry` | `RivalryScreen` | Team rivalries, match timeline, batter vs bowler |
| `dreamxi` | `DreamXiScreen` | List, builder, balance check, compare, delete |
| `records` | `RecordsExplorerScreen` | Progression, rarity, longest standing, watch |
| `knowledge` | `KnowledgeScreen` | Rules, field map, bowling, batting, quiz |
| `community_boards` | `CommunityBoardsScreen` | Community leading tables |
| `venues` | `VenueUniverseScreen` | Search, profile, compare |
| `archaeology`, `innings/{id}` | `ArchaeologyScreen` | Delivery explorer + turning points |
| `graph` | `GraphScreen` | Search, neighbours, stored counts |
| `discoveries` | `DiscoveriesScreen` | Anomaly cards with method and baseline |
| `atlas` | `AtlasScreen` | Country list and country profile |
| `daily` | `DailyScreen` | Briefing, challenge, favourites, feed |
| `predictions` | `PredictionsScreen` | Arena status, rules, leaderboard |

## Shared UI helpers

`feature/expansion/ExpansionUi.kt` holds `LoadState`, `runLoad`, `InfoNote`,
`NoteLine`, `TagLine`, `FactRow`, `BarRow`, `TapRow`, `jsonText`, `statLines`.
`BarRow` draws bars from plain boxes, so no chart library is added.
