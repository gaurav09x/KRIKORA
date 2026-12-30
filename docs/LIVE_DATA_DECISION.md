# LIVE DATA DECISION

Decision date: 16 December 2026
Decision: **Professional live scoring is DISABLED.** The zero-cost gate is not met by any evaluated source.

## Update: 28 December 2026 — live scorecard endpoint and detail page
The live list now gives each match a `source_id`: the real CricketData match UUID. `LiveMatch.id` stays the CRC32 integer used before. `GET /api/v1/live/match/{source_id}` calls CricketData `/match_scorecard` and returns a `match` object shaped like `MatchDetail` (teams, toss, outcome, innings, batting and bowling rows). The answer is cached per match: 10 minutes while the match is live, 24 hours when it has ended. A finished match costs one CricketData hit per day, so the 100 hits/day free limit is not used up by repeat views. The response has `enabled`, `provider`, `provider_name`, `match` and `note`; when the provider is off or has no scorecard, `match` is null and `message` or `error` says why. The key stays on the server. CricketData does not send extras, fall of wickets or partnerships, so these stay empty. Live scorecards are not part of KRIKORA's stored history and carry the label `PROVIDER DATA`.

In the app, live and recent cards on the Home and Live screens open a new detail screen (`LiveMatchDetailScreen`). The Live screen also shows a "Recent results · last 7 days" section. The full preview (`preview/full.html`) does the same.

## Update: 18 December 2026 — CricketData option (active)
The deployment owner supplied a CricketData API key (cricapi.com). A `CricketDataLiveProvider` now exists in `app/services/live.py`. To enable live scores set `LIVE_PROVIDER=cricketdata` and `CRICKETDATA_API_KEY=<key>` in the server `.env` file and restart the API. The key stays on the server. `GET /api/v1/live/status`, `/live/matches` and `/live/fixtures` then return CricketData matches: one upstream call (`/cricScore`, cached 60 s) gives live matches and matches for the next 7 days. Free plan limit is 100 hits per day. CricketData has no venue field, and its status text is shown as received. Live matches include only entries where `ms` is `live` and the status is not `Match starts at ...`.

## Update: 17 December 2026 — SportMonks option
The deployment owner supplied a SportMonks Cricket API plan. A `SportmonksLiveProvider` now exists in `app/services/live.py`. To enable live scores set `LIVE_PROVIDER=sportmonks` and `SPORTMONKS_API_KEY=<key>` in the server `.env` file and restart the API. The key stays on the server. `GET /api/v1/live/status`, `/live/matches` and `/live/fixtures` then return SportMonks data (cached 15 s). Without a key, or with `LIVE_PROVIDER=disabled`, the behaviour below still applies. SportMonks data is shown as received and is kept apart from KRIKORA's stored historical records.

## Gate requirements
A live provider must be: genuinely free with no paid plan or expiring credit, enough quota to serve unlimited app users, permit caching and public redistribution, cover worldwide competitions, provide live ball-by-ball or score updates, and be stable and documented.

## Evaluation (evidence checked 15-16 December 2026)

| Candidate | Free for live? | Quota for all users? | Redistribution permitted? | Live? | Verdict |
|---|---|---|---|---|---|
| Cricsheet | Yes | Bulk files, no API | Yes (ODC-By 1.0) | No — publishes completed matches after the match | Rejected for live |
| OpenCricket API | No for live — free Starter has no live scores and no ball-by-ball (1,000 requests/month, 10/minute, last 12 months). Live needs Developer at $14/month (250,000 requests/month) | No on free tier | No — key is per account and may not be shared; live data comes from ESPN's public scoreboard; free tier is not a redistribution licence | Paid only | Rejected for live |
| ESPNcricinfo public scoreboard | Free to browse, no licence | n/a | No — ESPN Terms of Use prohibit scraping/redistribution | Yes | Rejected (never scraped) |
| Sportradar / EntitySport / SportMonks / Roanuz / CricAPI | Paid contracts or paid tiers | Paid | Paid contract only | Yes | Rejected (recurring cost) |

Other candidates considered: official board/competition feeds (no free open licence found for live redistribution at this scope), community scraped datasets (unstable, uncertain permission — not used).

## What KRIKORA does instead
- Keeps a provider-independent interface (`LiveMatchProvider`, `LiveFixtureProvider`, `LiveScoreProvider`, `BallEventProvider` as a single protocol in `app/services/live.py`) with configuration switch `LIVE_PROVIDER`; today only `DisabledLiveProvider` is registered.
- `GET /api/v1/live/status` returns `live_scoring_enabled: false`, the reason, the evidence table and the list of evaluated sources.
- `GET /api/v1/live/matches` and `/live/fixtures` return empty lists with the message.
- The Android Home screen shows a "Live scoring not available" card with the reason.
- Stored historical matches are never labelled as live.
- **Community scoring** is available (separate, labelled `COMMUNITY_UNVERIFIED`) and is the only way to follow a match ball-by-ball in this release.

## When to revisit
Open a new review if a source appears that offers live scores under an open licence or a free tier that explicitly permits redistribution to unlimited users at zero recurring cost. Then implement a provider against the interface, add tests, and re-run this gate before enabling `LIVE_PROVIDER`.
