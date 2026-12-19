# DATA COVERAGE REPORT

Measured on the live database, 17 Dec 2026.

## Matches and players

| Item | Count |
|---|---|
| Matches | 26,797 |
| Matches with ball-by-ball | 23,605 |
| Scorecard-only matches (before 2002) | 3,192 |
| Players | 16,629 |
| Teams | 407 |
| Venues | 731 |
| Competitions | 1,747 |
| Date range | 1980-01-04 to 2026-12-14 |

## What each feature can use

| Feature | Needs | Has | Result |
|---|---|---|---|
| Player DNA (career, situations, consistency, venue/opponent, yearly) | batting/bowling innings rows | full archive | Available |
| DNA phase splits and style matchups | ball-by-ball with bowler | 23,605 matches | Available from 2002 only |
| Chase / innings simulation | legal deliveries per format | 23,605 matches | Available; format needs 1,000 legal balls |
| Tournament simulation | team names from the user | none | Always available (user input) |
| Era comparison | stored career totals | full archive | Available, descriptive only |
| Team rivalry | stored matches by pair | full archive | Available with minimum-match filter |
| Batter vs bowler | ball-by-ball with bowler | 2002 onwards | Available from 2002 only; small samples flagged |
| Record progression / rarity / longest standing | innings rows | full archive | Available |
| Record watch | recent innings | full archive | Available; estimates labelled |
| Investigations | depends on the key | varies | Each investigation states its own sample and limits |
| Anomaly Hunter | innings rows with balls | full archive | Available |
| Dream XI | user input + player careers | player table | Available, user content |
| Knowledge | curated JSON data | shipped | Available |
| Community leaderboards | published community matches | 0 published | Empty; states why |
| Venue Universe | matches, innings, deliveries | full archive | Available; venue coordinates absent |
| Archaeology (deliveries) | ball-by-ball | 2002 onwards | Pre-2002 innings return `available: false` with a reason |
| Graph | stored foreign keys | full archive | Available; long lists are truncated with a flag |
| Atlas | venue countries and teams | full archive | Available; coordinates are country centres |
| Daily briefing | matches on a date | full archive | Available; dates with no match return 0 results |
| Daily challenge | knowledge bank / player clues | shipped | Available |
| Prediction Arena | licensed fixtures | none | `BLOCKED_BY_DATA` |

## Known gaps in the source

- No ball-by-ball before 2002.
- Bowling style exists for about 2,004 players; batting style for about 2,252.
- No home/away flag in the source (country is the host country).
- Venue coordinates are not stored (coordinates note returned with the venue profile).
- Domestic T20 samples are thin for some competitions.
- Community database has 1 unpublished match and 0 published matches.
- Cricsheet withholds some competitions (for example Afghanistan men, Afghanistan
  Premier League, and some domestic tournaments such as Ranji Trophy).
