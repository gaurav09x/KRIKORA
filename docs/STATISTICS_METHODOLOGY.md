# STATISTICS METHODOLOGY

All figures come from stored deliveries and per-innings records. Code: `backend/app/statistics/engine.py` (pure rules) and `backend/app/services/stats_queries.py` (aggregation). Tests pin the rules against hand-calculated synthetic matches.

## General rules

- **Overs**: legal balls are counted. Over notation is `legal_balls // 6` + "." + `legal_balls % 6` (for example 10 balls = 1.4). Decimal overs are never used in arithmetic.
- **Legal ball**: a delivery that is not a wide and not a no-ball. Byes, leg-byes and penalty runs are legal balls.
- **Ball faced by batter**: every delivery except a wide. A no-ball is a ball faced.
- **Runs conceded by bowler**: batter runs + wides + no-balls. Byes, leg-byes and penalty runs are not charged to the bowler.
- **Bowler wickets**: bowled, caught, caught and bowled, lbw, stumped, hit wicket. Run out, retired hurt/out, obstructing the field, hit the ball twice, handled the ball, timed out are not credited to the bowler.
- **Team wickets**: all dismissals except retired hurt / retired not out.
- **Super overs**: stored as innings with `is_super_over = true` and excluded from player/team statistics.
- **Penalty runs**: innings total includes `penalty_runs.pre` and `penalty_runs.post`; they are not attributed to batters or bowlers.

## Batting

| Statistic | Definition |
|---|---|
| Innings | Number of innings in which the player batted (appeared as batter or non-striker) |
| Runs | Sum of batter runs |
| Balls faced | Deliveries faced (excludes wides, includes no-balls) |
| Not outs | Innings without a team dismissal |
| Dismissals | Innings − not outs |
| Average | Runs ÷ dismissals (`null` when dismissals = 0; shown as "—", never as 0 or infinity) |
| Strike rate | Runs × 100 ÷ balls faced (`null` when 0 balls) |
| Fours / Sixes | Deliveries with 4 or 6 batter runs (Cricsheet does not separate all-run fours, so this is the source-level boundary count) |
| Highest score | Max runs; `*` if that innings was not out; tie broken by not-out first, then fewer balls |
| 30s / 50s / 100s | Innings in ranges 30-49, 50-99, 100+ |
| Ducks | 0 runs and dismissed |
| Dot balls (batter) | Deliveries faced with 0 batter runs |
| Dot-ball % | Dots ÷ balls faced × 100 |
| Boundary % | (4×fours + 6×sixes) × 100 ÷ runs (boundary runs as share of runs) |

## Bowling

| Statistic | Definition |
|---|---|
| Innings | Number of innings bowled |
| Balls / Overs | Legal balls bowled / over notation |
| Runs conceded | Batter runs + wides + no-balls |
| Wickets | Bowler-credited dismissals |
| Average | Runs conceded ÷ wickets |
| Economy | Runs conceded ÷ (balls ÷ 6) |
| Strike rate | Balls ÷ wickets |
| Maidens | Completed over (6 legal balls by that bowler in that over) with 0 runs conceded (byes/leg-byes do not break a maiden; wides/no-balls do, because they add runs conceded) |
| Best figures | Most wickets, then fewest runs conceded, across innings |
| 3W / 5W hauls | Innings with ≥3 / ≥5 wickets |
| Dot balls (bowler) | Legal deliveries with 0 runs conceded |
| Boundary conceded % | (4×fours + 6×sixes conceded) × 100 ÷ runs conceded |

## Phases

- T20 / IT20: powerplay overs 0-5 (1-6), middle 6-14 (7-15), death 15-19 (16-20).
- ODI / ODM: powerplay 0-9 (1-10), middle 10-39 (11-40), death 40-49 (41-50).
- Test / multi-day: no phases (not offered).
- Phase figures are computed directly from deliveries, excluding super overs and innings after the second. Bowler phase runs conceded = batter runs + wides + no-balls.
- The API requires a `format` for phase queries and rejects others with 400.

## Partnerships and fall of wickets

- Fall of wickets: score and over at each team dismissal, in order.
- Partnerships: one per wicket plus one unbroken. Partnership runs = team runs from the start of the partnership up to and including the wicket ball; balls = legal balls in the same span. Partnership batter names are tracked by the batters at the crease; incoming batters are not known from deliveries, so the surviving batter is listed with the dismissed batter removed.

## Match and team

- Result codes: win, tie, draw, no_result, unknown. Text follows the source outcome (by runs, wickets, innings and runs, method such as D/L).
- Team record: played / won / lost / tied / draw / no_result; win % = won ÷ (won + lost) × 100.
- Net run rate (standings): (runs for ÷ overs faced) − (runs against ÷ overs bowled), excluding no-results and ties. A team bowled out is charged its full overs quota when `overs_limit` is known. Duckworth-Lewis revised targets are not adjusted. Points: win 2, tie 1, no result 1, loss 0. Standings are only produced for limited-overs competitions (T20, IT20, ODI, ODM).
- Venue average first-innings score: mean of first-innings totals of matches with at least one legal ball.

## Splits and scope

- Filters available: format, gender, competition, season, team, opponent, venue, date range, team type.
- Splits returned on player stats: by format, opponent, venue, season, competition.
- Averages and strike rates are `null` when the denominator is zero. Empty results mean "no stored matches in this scope", not "the player never played".

## NOT PROVIDED (source lacks the field)
Home/away splits, pace vs spin splits, bowler type, shot zones, wagon wheel, pitch map, bowling length/line, player ages/roles from match files.

## Predictive model: T20 chase win probability (`t20-chase-logreg-v1`)

- Task: at the end of each over in the second innings of a T20 match, estimate the probability that the chasing team wins.
- Features: runs needed, balls remaining, wickets lost, required run rate, current run rate.
- Training data: stored T20 matches with a winner (men's T20Is and IPL), chase states at over end, excluding decided states.
- Split: time-based by match date — first 80% train, last 20% test (test matches 2025-08-17 → 2026-12-14, 24,117 states; training capped at the latest 80,000 states).
- Baseline: "chase wins if required run rate ≤ 8.5".
- Metrics (16 Dec 2026): accuracy 0.7333, ROC AUC 0.8149, Brier 0.1744, log loss 0.5197; baseline accuracy 0.6451, Brier 0.3549.
- Calibration (predicted vs observed): 0-20%: 10.8% vs 10.0%; 20-40%: 30.0% vs 26.9%; 40-60%: 50.1% vs 45.7%; 60-80%: 69.9% vs 65.8%; 80-100%: 88.0% vs 91.1%.
- Metrics file: `data/models/t20_chase_metrics.json`. Model parameters: `data/models/t20_chase_model.pkl`.
- Every prediction carries `disclosure` and `limitations`; predictions are estimates, not facts.

## Expansion methods (milestones 1-12)

All definitions below are returned with the data (`metric_definitions`, `method`, `note`).

- **Player DNA axes**: each axis is scaled to 0-100 against stored anchors. Batting: strike rate, boundary percentage, average. Bowling: economy, dot-ball percentage, bowling strike rate. Rate metrics need a minimum innings count; style matchups need a minimum number of balls. Anchors and scale note are returned with the payload.
- **Situation splits**: innings grouped by first/second innings and by match total above or below the in-scope mean match total. The mean is returned as `mean_match_total_in_scope`. Not available for players with too few innings.
- **Consistency**: mean, median, standard deviation, share of scores 30+ and share under 10, from stored batting innings.
- **Phase splits**: batting strike rate and bowling economy per phase (powerplay, middle, death) from ball-by-ball data only. Before 2002 there are no deliveries, so no phase rows.
- **Simulation (chase, innings, tournament)**: empirical per-ball run distribution from stored legal deliveries (wicket probability, runs 0/1/2/3/4/6 and residual). Monte Carlo with fixed seed 20261216; outcome reported with a Wilson 95% confidence interval. Output is labelled `HYPOTHETICAL`. A format needs at least 1,000 legal balls or the call returns 400.
- **Historical chase baseline**: completed limited-overs chases grouped in 0.5-run required-rate buckets (target divided by overs limit at the start of the chase). Reports success rate per bucket and overall.
- **Era comparison**: sums stored career totals for each selection and compares them descriptively. It does not claim cross-era equivalence.
- **Rivalries**: walked from stored matches by team pair. A pair needs the minimum match count shown in the response. Player matchups count legal balls, runs, dismissals, strike rate, average and dot percentage; a small-sample flag is returned.
- **Record progression**: replays stored innings in date order and records every time the leading value changes (value, holder, date, match).
- **Rarity**: occurrences divided by qualifying innings, multiplied by 100. A sample-adequacy flag is returned. Only events in `/records/options` are accepted.
- **Longest standing**: years between the date a current record was set and today.
- **Record watch**: current total, next milestone, recent runs (or wickets) per innings, and estimated innings to the milestone. The projection method is returned with the rows.
- **Anomaly Hunter**: z-score against all qualifying innings (minimum balls per innings), reported only above the documented threshold. Statistics, baseline and sample size are part of each discovery.
- **Dream XI balance**: fixed role and bowling-type rules (minimum batters/all-rounders, bowlers/all-rounders, wicketkeeper, all-rounder, spin required). Evaluation returns strengths and gaps. All Dream XI data is `USER_CONTENT`.
- **Turning points**: deterministic rules on stored deliveries - an over with 18+ runs at 2x the innings mean is expensive; two wickets in an over is a cluster; an over at 2.5x the previous over (12+ runs) is acceleration. These are candidates, not proof of cause.
- **Venue scoring type**: label from the venue first-innings profile (average, highest, lowest) with the rule text returned in `scoring_note`. Coordinates are not available for venues, so no map pin is shown.
- **Atlas**: country match, team, venue, competition and player counts from stored rows. Country coordinates are reference points, not venue locations.
- **Graph**: entity neighbours walked from stored foreign keys; response states whether the list was truncated.
- **Daily challenge**: deterministic pick by date (knowledge question on even days, player mystery on odd days when data exists). Attempts are stored per `owner_key`.
- **Prediction Arena**: status-only. No licensed fixtures source exists, so entry and scoring are not open. No money, no betting odds.
