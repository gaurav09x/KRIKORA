# API REFERENCE (v1)

Base URL (local): `http://127.0.0.1:8000/api/v1`
Interactive docs: `http://127.0.0.1:8000/docs` (OpenAPI JSON at `/openapi.json`).

## Conventions
- JSON responses. Errors use one shape:
  `{"error": {"code": "NOT_FOUND", "message": "...", "details": {...}}}`
  Codes: `NOT_FOUND` (404), `BAD_REQUEST` (400), `FORBIDDEN` (403), `CONFLICT` (409), `VALIDATION_ERROR` (422), `RATE_LIMITED` (429), `UNAVAILABLE` (503), `INTERNAL_ERROR` (500).
- Pagination: `page` (≥1), `page_size` (≤100). Responses include `items`, `page`, `page_size`, `total`, `pages`.
- Read caching: `X-Cache: HIT|MISS` header on cacheable endpoints (TTL `CACHE_TTL_SECONDS`, default 120 s). Filtered match lists bypass the cache (`BYPASS`).
- Rate limits: 240 requests/minute per client; 120/minute for community writes. 429 includes `Retry-After`.
- Dates: ISO `YYYY-MM-DD`.
- Match types follow Cricsheet: `Test`, `ODI`, `T20` (T20 internationals and IPL), `ODM`, `IT20`, `MDM`.

## Endpoints

### Meta
| Method | Path | Notes |
|---|---|---|
| GET | `/` | Brand, tagline, attribution, `live_scoring_enabled: false` |
| GET | `/api/v1/health` | Status and counts (matches, players, sources) |
| GET | `/api/v1/config/brand` | Brand config (one place to change the name) |
| GET | `/api/v1/app/release` | Latest Android release info: `version_code`, `version_name`, `download_path`, `download_available`, `sha256`, `size_bytes`, `notes`, `published_at` |
| GET | `/api/v1/app/download` | Latest APK package (`application/vnd.android.package-archive`); 404 until the APK is placed on the server |

### Matches
| Method | Path | Query / notes |
|---|---|---|
| GET | `/api/v1/matches` | `format`, `gender`, `country` (host country of the venue), `category` (`international`, `league`, `domestic`, or a comma list e.g. `international,league`), `team_id`, `competition_id`, `season`, `venue_id`, `date_from`, `date_to`, `team_type`, `has_result`, `sort=date_desc|date_asc`, `page`, `page_size`. `international` = national teams; `league` = club T20/franchise competitions (IPL, BBL, PSL, The Hundred, Vitality Blast and similar names); `domestic` = other club cricket. The app homepage uses `category=international,league` by default. |
| GET | `/api/v1/matches/options` | Formats (`code`, `label`, `matches`) and countries (`name`, `matches`) that exist in stored data, for filter chips |
| GET | `/api/v1/matches/{match_id}` | `include_deliveries=true` adds the ball-by-ball timeline |
| GET | `/api/v1/matches/{match_id}/insights` | Deterministic insights with evidence, sample size, rule |

Match centre payload: metadata, teams, venue, competition, toss, outcome, player of match, officials, per-innings scorecard (batting card, bowling card, extras, fall of wickets, partnerships), match statistics, `data` block (source, licence, attribution, completeness, limitations), `record_type: OFFICIAL`.

### Players
| Method | Path | Query |
|---|---|---|
| GET | `/api/v1/players` | `q`, `format`, `page`, `page_size` |
| GET | `/api/v1/players/{player_id}` | Profile, aliases, career by format, records, recent batting/bowling, data coverage note. Includes Wikidata fields when present: `full_name`, `country`, `date_of_birth`, `photo_url`, `photo_credit` |
| GET | `/api/v1/players/{player_id}/stats` | `format`, `gender`, `competition_id`, `season`, `venue_id`, `opponent_id`, `team_id`, `date_from`, `date_to` → totals + splits by format/opponent/venue/season/competition |
| GET | `/api/v1/players/{player_id}/insights` | `format` — deterministic form, milestone, venue, matchup insights |
| GET | `/api/v1/players/compare` | `player_ids=1,2[,3]` (2-5 ids) + same scope filters |

### Teams, competitions, venues
| Method | Path | Query |
|---|---|---|
| GET | `/api/v1/teams` | `q`, `team_type`, `page`, `page_size` |
| GET | `/api/v1/teams/{team_id}` | `format` — record overall/by-format, head-to-head, top contributors, recent matches |
| GET | `/api/v1/teams/{team_id}/venue-record` | `venue_id` |
| GET | `/api/v1/competitions` | `q`, `gender`, `page`, `page_size` |
| GET | `/api/v1/competitions/{competition_id}` | Seasons and dates |
| GET | `/api/v1/competitions/{competition_id}/seasons/{season}/standings` | Points table + NRR (limited-overs only; otherwise `available: false` with reason) |
| GET | `/api/v1/competitions/{competition_id}/leaders` | `season`, `kind=batting|bowling`, `metric`, `limit`, `min_balls` |
| GET | `/api/v1/venues` | `q`, `page`, `page_size` |
| GET | `/api/v1/venues/{venue_id}` | Matches, first-innings average, toss choices |

### Statistics and records
| Method | Path | Notes |
|---|---|---|
| GET | `/api/v1/statistics/filters` | Available formats, genders, competitions, metrics, phases |
| GET | `/api/v1/statistics/leaders` | `category=batting|bowling`, `metric`, `format`, `gender`, `competition_id`, `season`, `venue_id`, `phase=powerplay|middle|death`, `limit`, `min_balls`. Batting metrics: runs, average, strike_rate, high_score, hundreds, fifties, sixes, fours. Bowling metrics: wickets, economy, average, strike_rate, maidens, dots, best_innings. Phase metrics: batting runs, strike_rate, sixes, boundaries; bowling wickets, economy, average, strike_rate, dots (default min 30 balls in phase) |
| GET | `/api/v1/statistics/matchups` | `batter_id`, `bowler_id`, `format` — balls, runs, dismissals, SR |
| GET | `/api/v1/records` | `format`, `gender`, `competition_id`, `season`, `date_from`, `date_to`, `limit` — combines all record categories |
| GET | `/api/v1/records/{topic}` | `most_runs`, `most_wickets`, `highest_scores`, `best_bowling`, `most_sixes`, `most_hundreds`, `most_fifties`, `most_fours` |

### Search
`GET /api/v1/search?q=...&limit=5` → groups: `players`, `teams`, `venues`, `competitions`, `matches`, `records`. Player aliases are searched.

### Coverage and data sources
| Method | Path | Notes |
|---|---|---|
| GET | `/api/v1/coverage` | Full latest coverage overview (overall, formats, genders, sources, competitions, countries, gaps) |
| GET | `/api/v1/coverage/summary` | Compact summary for the app |
| GET | `/api/v1/coverage/freshness` | `format`, `competition_id`, `gender` → label "Historical data verified through: ..." |
| GET | `/api/v1/coverage/gaps` | `gap_type`, `competition_id`, `limit` |
| GET | `/api/v1/coverage/export` | `format=json|csv` download |
| GET | `/api/v1/data-sources` | Registry with licences, permissions, attribution |
| GET | `/api/v1/data-sources/import-runs` | Import history with counts |

### Community scoring
| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/api/v1/community/matches` | none | `published_only` (default true), `page`, `page_size` |
| POST | `/api/v1/community/matches` | none | Body: title, venue_text, team1_name, team2_name, team1_players[], team2_players[], overs_limit, scorer_name. Returns the match and a one-time `scorer_key` |
| GET | `/api/v1/community/matches/{id}/scorecard` | none | Scorecard computed from non-voided events, `COMMUNITY_UNVERIFIED` notice |
| POST | `/api/v1/community/matches/{id}/events` | `X-Scorer-Key` | Body: client_event_id, innings_number, batter_name, bowler_name, non_striker_name, batter_runs, extra_runs, extra_type (wide/noball/bye/legbye), wicket_kind, player_out. Idempotent on client_event_id |
| POST | `/api/v1/community/matches/{id}/events/{event_id}/correct` | `X-Scorer-Key` | Body: reason + changed fields. Voids old event, adds revision, writes audit log |
| POST | `/api/v1/community/matches/{id}/publish` | `X-Scorer-Key` | Makes the match visible in the public list |
| POST | `/api/v1/community/matches/{id}/complete` | `X-Scorer-Key` | Body: winner, result_text |
| GET | `/api/v1/community/matches/{id}/audit` | none | Full change history |
| POST | `/api/v1/community/matches/{id}/report` | none | Abuse report |
| POST | `/api/v1/community/matches/{id}/moderate?action=hide|restore|mark_reviewed` | `X-Admin-Token` | Admin only |

### Intelligence and live
| Method | Path | Notes |
|---|---|---|
| POST | `/api/v1/intelligence/query` | Body: `{"question": "..."}` → structured, parameterised answer or honest `supported: false` |
| GET | `/api/v1/intelligence/query/examples` | Supported question examples |
| POST | `/api/v1/intelligence/predict/chase` | Body: target, score, overs_completed, wickets_lost, overs_limit → probability, confidence, state, model metrics, disclosure (503 if model not trained) |
| GET | `/api/v1/intelligence/predict/model` | Trained flag and metrics |
| GET | `/api/v1/live/status` | Provider status (`enabled` true when a key is set on the server), reason, evidence table |
| GET | `/api/v1/live/matches` | Live matches from the provider (empty list with an honest message when disabled or no match is live) |
| GET | `/api/v1/live/fixtures?days=7` | Upcoming fixtures from the provider for the next `days` days |
| GET | `/api/v1/live/recent?days=7` | Recently finished matches from the provider for the last `days` days |

## Expansion endpoints (milestones 1-12)
All paths are under `/api/v1`. Every read payload carries a `coverage` block (record type, date range, matches in scope, sample size, sources). Static paths are registered before parameterised ones.

| Method | Path | Notes |
|---|---|---|
| GET | `/players/{id}/dna?format=` | Player DNA: career, axes, situations, consistency, phase splits, venue/opponent splits, yearly timeline, style matchups, metric definitions |
| GET | `/players/dna/compare?player_ids=130,200&format=` | 2-4 players, same format scope |
| GET | `/simulations/model?format=T20` | Ball model input and historical chase baseline |
| POST | `/simulations/chase` | Body: target, score, wickets_lost, overs_completed, overs_limit, format, trials. HYPOTHETICAL, Wilson 95% CI, fixed seed 20261216 |
| POST | `/simulations/match` | Body: score, wickets_lost, overs_completed, overs_limit, format, trials. Projection + scenario tree |
| POST | `/simulations/tournament` | Body: teams, played, remaining, points_win, points_tie, qualify, trials |
| POST | `/simulations/era` | Body: players_a, players_b, label_a, label_b. Descriptive comparison only |
| GET | `/rivalries/teams?format=&limit=` | Top team pairs (minimum matches filter) |
| GET | `/rivalries/teams/{team_a_id}/{team_b_id}` | Head-to-head: by format, by venue, timeline, totals, leaders |
| GET | `/rivalries/players?batter_id=&bowler_id=&format=` | Ball-by-ball batter vs bowler matchup |
| GET | `/records/options` | Valid progression categories and rarity events |
| GET | `/records/progression?category=&format=&gender=` | Record changes over time |
| GET | `/records/rarity?event=&format=&gender=` | Occurrences per 100 qualifying innings |
| GET | `/records/longest-standing?format=&limit=` | Current records with years standing |
| GET | `/records/watch?format=&limit=` | Milestone watch with projection method |
| GET | `/investigations` | Fixed investigation list with required params |
| POST | `/investigations/query` | Body: `{"key": "...", "params": {...}}` (not `question_key`) |
| GET | `/discoveries?category=&format=&limit=` | Statistical outliers with method, baseline, sample size |
| GET | `/dream-teams?owner_key=&public_only=&limit=` | Saved Dream XIs. `record_type = USER_CONTENT` |
| POST | `/dream-teams` | Body: name, owner_key, format, era_from, era_to, country_filter, players |
| GET | `/dream-teams/{id}` | Team, balance evaluation, statistical summary, roster |
| GET | `/dream-teams/compare?team_a=&team_b=` | Side-by-side role, bowling type and career totals |
| PATCH | `/dream-teams/{id}?owner_key=` | Update name, format, public flag, captains or players |
| DELETE | `/dream-teams/{id}?owner_key=` | Delete a team |
| POST | `/dream-teams/{id}/share?owner_key=&is_public=true` | Publish or hide a team |
| GET | `/knowledge/rules`, `/knowledge/rules/{slug}` | Rules sections with references |
| GET | `/knowledge/field` | Field positions (x, y), zones, coordinate note |
| GET | `/knowledge/bowling`, `/knowledge/batting` | Curated skill entries |
| GET | `/knowledge/challenges?topic=` | Challenge bank |
| POST | `/knowledge/challenges/answer` | Body: challenge_id, answer |
| GET | `/community/leaderboards?limit=` | Community-scored matches only, `COMMUNITY_UNVERIFIED` |
| GET | `/innings/{innings_id}/deliveries?over_from=&over_to=&page=&page_size=` | Delivery explorer (2002 onwards only) |
| GET | `/innings/{innings_id}/turning-points` | Deterministic turning-point candidates with the rule text |
| GET | `/venues/search?q=&country=&limit=` | Venue search |
| GET | `/venues/{id}/universe` | Venue profile: scoring, formats, team records, totals, leaders |
| GET | `/venues/compare?venue_ids=1,2` | 2-4 venues |
| GET | `/cricket-atlas` | Countries with stored matches |
| GET | `/cricket-atlas/{country}` | Country profile: teams, venues, competitions, player sample |
| GET | `/graph` | Graph overview: entity types, relations, counts |
| GET | `/graph/search?q=&limit=` | Entity search |
| GET | `/graph/{entity_type}/{entity_id}?limit=` | Neighbours of one entity |
| GET | `/daily/briefing?day=&format=` | Results on a day, historical notes, milestone spotlight, upcoming status |
| GET | `/daily/challenge?day=&owner_key=` | Daily challenge (knowledge or player mystery) with attempt state |
| POST | `/daily/challenge/answer` | Body: owner_key, day, answer |
| GET | `/daily/challenge/history?owner_key=` | Past attempts |
| GET | `/favorites?owner_key=` | Saved favourites |
| POST | `/favorites` | Body: owner_key, entity_type, entity_id, label |
| GET | `/favorites/feed?owner_key=` | Personal feed |
| DELETE | `/favorites/{id}?owner_key=` | Remove a favourite |
| GET | `/predictions/status` | `BLOCKED_BY_DATA` with reason and rules |
| GET | `/predictions/leaderboard` | Empty list with note |

## Example
```bash
curl "http://127.0.0.1:8000/api/v1/matches?format=T20&gender=male&team_type=international&page_size=2"
curl "http://127.0.0.1:8000/api/v1/statistics/leaders?category=batting&metric=runs&format=ODI&gender=male&limit=5"
curl -X POST http://127.0.0.1:8000/api/v1/intelligence/query -H "Content-Type: application/json" -d '{"question":"Best death-over bowlers in T20"}'
```

## 17 Dec 2026 additions

### Search by name
- `GET /api/v1/players?q=<name>` — ranks exact and prefix full-name matches first,
  then players with more stored innings. Example: `?q=kohli` returns Virat Kohli first.
- `GET /api/v1/search?q=<name>&limit=5` — players (with `display_name`), teams,
  venues, competitions, matches, record topics.
- `GET /api/v1/innings/search?q=<player or team name>&limit=12` — innings matched by
  stored player or team name, newest first. Each item: `innings_id`, `match_id`,
  `match_date`, `match_type`, `match_label`, `batting_team`, `innings_number`,
  `score_text`, `has_ball_by_ball`.

### Venue names
- `GET /api/v1/rivalries/teams/{a}/{b}` — each `by_venue` row now has `venue_name`.

### Live data (CricketData or SportMonks)
Set `LIVE_PROVIDER` and the matching key in the project root `.env` file (same folder as `.env.example`):

- `LIVE_PROVIDER=cricketdata` and `CRICKETDATA_API_KEY=<key>` — CricketData API (cricapi.com).
  Free plan is 100 hits per day. One upstream call (`/cricScore`) returns live, upcoming
  and recent matches. The server caches it for 60 seconds.
- `LIVE_PROVIDER=sportmonks` and `SPORTMONKS_API_KEY=<key>` — SportMonks Cricket API v2.0.
  Cached for 15 seconds.

Keys stay on the server and are not written to logs. Upstream URLs are not logged,
so the key never appears in `api_server.log`. `LIVE_PROVIDER=disabled` (default) turns live data off.

- `GET /api/v1/live/status` — `enabled`, `provider`, `provider_name`, `reason`,
  `message`, `decision_evidence`. `live_scoring_enabled` is true only when enabled.
- `GET /api/v1/live/matches` — `{"enabled", "provider", "provider_name", "count", "matches": [...], "note"}`.
  Each match: `id`, `status`, `is_live`, `note`, `live`, `starting_at`, `format`,
  `round`, `league`, `venue` (`name`, `city`, `country`), `home_team`, `away_team`,
  `scores[]` (`team_id`, `team`, `inning`, `runs`, `wickets`, `overs`), `category`
  (`international`, `league`, `domestic`, `other`) and `priority` (10 international,
  20 league, 30 domestic, 40 other; lower comes first).
  `is_live` is true only when the match is in progress:
  SportMonks status not `NS`/`Finished`/abandoned/cancelled; CricketData `ms` is `live`
  and status is not `Match starts at ...`. On a provider error:
  `{"enabled": true, "error": "...", "matches": []}`.
- `GET /api/v1/live/fixtures?days=7` — upcoming matches from now to now + days, in the
  same priority order (international first, then leagues, then domestic), then by start
  time. Same match shape. `scores[]` is filled for started or finished matches.
  CricketData returns at most 100 rows. CricketData has no venue field, so `venue` is null
  for CricketData matches. CricketData ids are UUIDs; the API converts them to a stable
  positive integer `id` for the app.
- `GET /api/v1/live/recent?days=7` — finished matches from the last `days` days
  (`ms=result` for CricketData, `Finished` for SportMonks), same match shape, same
  priority order, newest first inside each group. CricketData returns at most 100 rows.
- `category` is guessed from the series name because CricketData has no match category
  field. Keywords decide it: `tour of`, `T20I`, `ICC`, `World Cup`, `Asia Cup`,
  `qualifier`, `tri-series` mean international; `league`, `Big Bash`, `IPL`, `ILT20`
  and similar mean league; `Vijay Hazare`, `CSA`, `Ranji`, `County` and similar mean
  domestic. The app shows the category as a filter chip.
- When no match is live, `/live/matches` returns `matches: []` (honest, not an error).
  The app shows "No match is live right now" and the upcoming fixtures below it.
- Home page sections: Live now shows auto-moving cards (one card set repeats, so the
  loop is smooth), Upcoming and Recent results show scrollable card rows. Every section
  has its own category filter and a Show more / Show less switch for the full list.
  The same priority order is used in all three sections and in the Live Scores screen.

### Full names
Feature payloads now show the stored full name for players (`player_names`), with
the short name only as a fallback when no full name is stored.
