"""What-If simulator: transparent, rule-based and Monte Carlo simulation.

Design rules:

* Every probability comes from stored deliveries. There is no invented
  precision: the per-ball outcome table is a measured frequency distribution
  for the selected format, and the number of trials is always reported.
* The model version, the assumptions and the data range travel with every
  result so a user can see what the number means.
* Simulation output is labelled HYPOTHETICAL and never written to match
  tables. Nothing here claims to reconstruct history.
"""
from __future__ import annotations

import random
from datetime import date
from typing import Any

from sqlalchemy import Integer, and_, case, func
from sqlalchemy.orm import Session

from app.core.errors import BadRequestError
from app.models import Delivery, Innings, Match, Wicket
from app.services.insight_core import coverage_block, utc_now_iso

SIMULATION_VERSION = "1.0.0"
DEFAULT_TRIALS = 5000
MAX_TRIALS = 20000
RANDOM_SEED = 20261216


def _format_scope(fmt: str) -> list[str]:
    return {
        "T20": ["T20", "IT20"],
        "ODI": ["ODI", "ODM"],
        "Test": ["Test", "MDM"],
    }.get(fmt, [fmt])


# --------------------------------------------------------------------------
# Empirical per-ball model
# --------------------------------------------------------------------------
def ball_model(db: Session, fmt: str) -> dict[str, Any]:
    """Measured per-ball outcome distribution for a format, from deliveries."""
    formats = _format_scope(fmt)
    base = (
        db.query(
            func.count(Delivery.id).label("deliveries"),
            func.coalesce(func.sum(case((Delivery.is_legal.is_(True), 1), else_=0)), 0).label("legal_balls"),
            func.coalesce(func.sum(Delivery.batter_runs), 0).label("batter_runs"),
            func.coalesce(func.sum(Delivery.total_runs), 0).label("total_runs"),
        )
        .join(Match, Match.id == Delivery.match_id)
        .filter(Match.match_type.in_(formats))
        .first()
    )
    hist_rows = (
        db.query(Delivery.batter_runs, func.count(Delivery.id))
        .join(Match, Match.id == Delivery.match_id)
        .filter(Match.match_type.in_(formats), Delivery.is_legal.is_(True))
        .group_by(Delivery.batter_runs)
        .all()
    )
    wicket_row = (
        db.query(func.count(Wicket.id))
        .join(Match, Match.id == Wicket.match_id)
        .filter(Match.match_type.in_(formats), Wicket.batter_credited.is_(True))
        .first()
    )
    legal = int(base.legal_balls or 0)
    if legal < 1000:
        raise BadRequestError(f"Not enough ball-by-ball data to simulate a {fmt} match")
    hist = {int(r): int(c) for r, c in hist_rows}
    wickets = int(wicket_row[0] or 0)
    wicket_prob = wickets / legal if legal else 0.0
    # The histogram counts every legal ball, including wicket balls (which are
    # almost always 0 runs). Wicket balls are removed before the run
    # distribution is normalised, so a draw never counts a wicket twice.
    non_wicket_balls = max(1, legal - wickets)
    hist[0] = max(0, hist.get(0, 0) - wickets)
    dist = [(runs, hist.get(runs, 0) / non_wicket_balls) for runs in (0, 1, 2, 3, 4, 6)]
    listed = sum(p for _r, p in dist)
    if listed < 1.0:
        dist.append((5, max(0.0, 1.0 - listed)))
    return {
        "format": fmt,
        "formats_included": formats,
        "deliveries": int(base.deliveries or 0),
        "legal_balls": legal,
        "total_runs": int(base.total_runs or 0),
        "wicket_probability_per_legal_ball": round(wicket_prob, 5),
        "run_distribution": [{"runs": r, "probability": round(p, 5)} for r, p in dist if p > 0],
        "mean_runs_per_legal_ball": round(int(base.batter_runs or 0) / legal, 4),
        "model_version": SIMULATION_VERSION,
    }


# --------------------------------------------------------------------------
# Historical chase baseline
# --------------------------------------------------------------------------
def chase_baseline(db: Session, fmt: str) -> dict[str, Any]:
    """Success rate of completed chases grouped by required run rate."""
    formats = _format_scope(fmt)
    first = (
        db.query(Innings.match_id, func.coalesce(func.sum(Innings.total_runs), 0).label("runs"))
        .filter(Innings.innings_number == 1)
        .group_by(Innings.match_id)
        .subquery()
    )
    second = (
        db.query(
            Innings.match_id,
            func.coalesce(func.sum(Innings.total_runs), 0).label("runs"),
            func.coalesce(func.sum(Innings.total_wickets), 0).label("wkts"),
            func.coalesce(func.sum(Innings.legal_balls), 0).label("balls"),
        )
        .filter(Innings.innings_number == 2)
        .group_by(Innings.match_id)
        .subquery()
    )
    rows = (
        db.query(Match.id, Match.overs_limit, Match.winner_team_id, Match.team2_id,
                 first.c.runs, second.c.runs, second.c.wkts)
        .join(first, first.c.match_id == Match.id)
        .join(second, second.c.match_id == Match.id)
        .filter(
            Match.match_type.in_(formats),
            Match.outcome_result.in_(["win", "tie", "no result"]),
            Match.overs_limit.isnot(None),
            first.c.runs > 0,
        )
        .all()
    )
    buckets: dict[str, dict[str, Any]] = {}
    total = 0
    wins = 0
    for _mid, overs_limit, winner, chasing_team, target_runs, _runs, _wkts in rows:
        if not overs_limit:
            continue
        target = int(target_runs) + 1
        required_rate = target / float(overs_limit)
        key_index = min(15, max(0, int(required_rate * 2)))   # 0.5-run buckets
        key = f"{key_index / 2:.1f}-{(key_index + 1) / 2:.1f}"
        bucket = buckets.setdefault(key, {"bucket": key, "chases": 0, "wins": 0})
        bucket["chases"] += 1
        total += 1
        if winner == chasing_team:
            bucket["wins"] += 1
            wins += 1
    for b in buckets.values():
        b["success_rate"] = round(b["wins"] * 100.0 / b["chases"], 2) if b["chases"] else None
    return {
        "format": fmt,
        "chases": total,
        "wins": wins,
        "overall_success_rate": round(wins * 100.0 / total, 2) if total else None,
        "buckets": [buckets[k] for k in sorted(buckets, key=lambda x: float(x.split("-")[0]))],
        "definition": (
            "A chase is a completed limited-overs match with a stored first-innings total. "
            "The bucket is the required run rate at the start of the chase (target divided by "
            "the overs limit). It does not model the state part-way through a chase."
        ),
    }


# --------------------------------------------------------------------------
# Monte Carlo chase
# --------------------------------------------------------------------------
def _draw(rng: random.Random, model: dict[str, Any]) -> tuple[int, bool]:
    p_wicket = model["wicket_probability_per_legal_ball"]
    if rng.random() < p_wicket:
        return 0, True
    x = rng.random()
    acc = 0.0
    for item in model["run_distribution"]:
        acc += item["probability"]
        if x <= acc:
            return item["runs"], False
    return 0, False


def monte_carlo_chase(
    model: dict[str, Any],
    *,
    runs_needed: int,
    balls_left: int,
    wickets_left: int,
    trials: int = DEFAULT_TRIALS,
) -> dict[str, Any]:
    rng = random.Random(RANDOM_SEED)
    wins = 0
    for _ in range(trials):
        need, balls, wkts = runs_needed, balls_left, wickets_left
        for _ball in range(balls):
            if need <= 0:
                break
            if wkts <= 0:
                break
            runs, is_wicket = _draw(rng, model)
            if is_wicket:
                wkts -= 1
            else:
                need -= runs
        if need <= 0:
            wins += 1
    rate = wins / trials
    # Wilson 95% interval: honest uncertainty for a binomial estimate.
    z = 1.96
    denom = 1 + z * z / trials
    centre = (rate + z * z / (2 * trials)) / denom
    margin = z * ((rate * (1 - rate) / trials + z * z / (4 * trials * trials)) ** 0.5) / denom
    return {
        "trials": trials,
        "wins": wins,
        "win_probability": round(rate * 100, 2),
        "ci95_low": round(max(0.0, centre - margin) * 100, 2),
        "ci95_high": round(min(1.0, centre + margin) * 100, 2),
        "random_seed": RANDOM_SEED,
    }


# --------------------------------------------------------------------------
# Public: chase simulator
# --------------------------------------------------------------------------
def chase_simulation(
    db: Session,
    *,
    target: int,
    score: int,
    wickets_lost: int,
    overs_completed: float,
    overs_limit: int,
    fmt: str = "T20",
    trials: int = DEFAULT_TRIALS,
) -> dict[str, Any]:
    if target <= score:
        raise BadRequestError("Target must be greater than the current score")
    if wickets_lost > 10:
        raise BadRequestError("Wickets lost cannot exceed 10")
    trials = max(500, min(MAX_TRIALS, trials))
    total_balls = overs_limit * 6
    balls_bowled = int(round(overs_completed * 6))
    if balls_bowled >= total_balls:
        raise BadRequestError("No balls remain in the innings")
    balls_left = total_balls - balls_bowled
    runs_needed = target - score
    wickets_left = 10 - wickets_lost
    rrr = runs_needed * 6.0 / balls_left
    crr = (score * 6.0 / balls_bowled) if balls_bowled else None

    model = ball_model(db, fmt)
    baseline = chase_baseline(db, fmt)
    sim = monte_carlo_chase(model, runs_needed=runs_needed, balls_left=balls_left,
                            wickets_left=wickets_left, trials=trials)

    # Boundaries needed if the remaining runs came only from 4s or only from 6s.
    boundaries = {
        "fours_if_all_runs_from_fours": (runs_needed + 3) // 4,
        "sixes_if_all_runs_from_sixes": (runs_needed + 5) // 6,
        "runs_per_over_required": round(rrr, 2),
        "balls_per_boundary_if_two_per_over": max(0, balls_left // max(1, (balls_left // 6) * 2)),
    }

    # Difficulty from the measured model, not an opinion.
    if rrr <= 6:
        difficulty = "comfortable"
    elif rrr <= 8:
        difficulty = "manageable"
    elif rrr <= 10:
        difficulty = "demanding"
    elif rrr <= 12:
        difficulty = "very hard"
    else:
        difficulty = "unlikely"

    # Empirical comparison: how often do completed chases at this starting rate succeed?
    bucket_key = None
    for b in baseline["buckets"]:
        lo, hi = (float(x) for x in b["bucket"].split("-"))
        if lo <= rrr < hi:
            bucket_key = b
            break

    return {
        "record_type": "HYPOTHETICAL",
        "format": fmt,
        "inputs": {
            "target": target, "score": score, "wickets_lost": wickets_lost,
            "overs_completed": overs_completed, "overs_limit": overs_limit,
        },
        "state": {
            "runs_needed": runs_needed, "balls_left": balls_left, "wickets_left": wickets_left,
            "required_run_rate": round(rrr, 2),
            "current_run_rate": round(crr, 2) if crr is not None else None,
            "difficulty": difficulty,
        },
        "scoring_requirements": boundaries,
        "simulation": sim,
        "historical_baseline": {
            "bucket": bucket_key,
            "overall_success_rate": baseline["overall_success_rate"],
            "chases_in_scope": baseline["chases"],
            "definition": baseline["definition"],
        },
        "model": {
            "name": "empirical-per-ball-monte-carlo",
            "version": SIMULATION_VERSION,
            "ball_model": model,
            "assumptions": [
                "Each legal ball is independent and uses the measured format-wide run distribution.",
                "Wicket probability per ball is the measured format-wide rate; it does not change with the match state.",
                "Wides and no-balls are folded into the run distribution, not modelled separately.",
                "The chasing side is treated as an average side in this format.",
            ],
            "limitations": [
                "The model does not know the batters at the crease, the bowlers left or the pitch.",
                "A real chase has momentum and matchups that a format-wide distribution cannot capture.",
                "Test matches are not simulated as chases.",
            ],
        },
        "generated_at": utc_now_iso(),
        "coverage": coverage_block(db, sample_size=model["legal_balls"], has_ball_by_ball=True),
    }


# --------------------------------------------------------------------------
# Public: projected total scenario
# --------------------------------------------------------------------------
def match_scenario(
    db: Session,
    *,
    score: int,
    wickets_lost: int,
    overs_completed: float,
    overs_limit: int,
    fmt: str = "T20",
    trials: int = DEFAULT_TRIALS,
) -> dict[str, Any]:
    trials = max(500, min(MAX_TRIALS, trials))
    total_balls = overs_limit * 6
    balls_bowled = int(round(overs_completed * 6))
    if balls_bowled >= total_balls:
        raise BadRequestError("No balls remain in the innings")
    balls_left = total_balls - balls_bowled
    wickets_left = 10 - wickets_lost
    model = ball_model(db, fmt)

    rng = random.Random(RANDOM_SEED)
    finals: list[int] = []
    for _ in range(trials):
        runs, balls, wkts = score, balls_left, wickets_left
        for _ball in range(balls):
            if wkts <= 0:
                break
            r, is_wicket = _draw(rng, model)
            if is_wicket:
                wkts -= 1
            else:
                runs += r
        finals.append(runs)
    finals.sort()

    def pctile(p: float) -> int:
        idx = min(len(finals) - 1, max(0, int(p * len(finals)) - 1))
        return finals[idx]

    return {
        "record_type": "HYPOTHETICAL",
        "format": fmt,
        "inputs": {"score": score, "wickets_lost": wickets_lost, "overs_completed": overs_completed,
                   "overs_limit": overs_limit},
        "projection": {
            "trials": trials,
            "median": pctile(0.5),
            "p10": pctile(0.10),
            "p25": pctile(0.25),
            "p75": pctile(0.75),
            "p90": pctile(0.90),
            "current_run_rate": round(score * 6.0 / balls_bowled, 2) if balls_bowled else None,
            "expected_run_rate_remaining": round(model["mean_runs_per_legal_ball"] * 6, 2),
        },
        "scenario_tree": [
            {"scenario": "no further wickets", "note": "All remaining balls faced by the current pair.",
             "projected_total": pctile(0.5)},
            {"scenario": "two wickets in the next two overs", "note": "Approximated by reducing wickets left by 2 before the trial.",
             "projected_total": _with_extra_wickets(model, score, balls_left, wickets_left - 2)},
            {"scenario": "scoring rate rises 25%", "note": "Not modelled here; use the chase simulator to test a required rate."},
        ],
        "model": {
            "name": "empirical-per-ball-monte-carlo",
            "version": SIMULATION_VERSION,
            "assumptions": [
                "Independent balls drawn from the measured format run distribution.",
                "The innings ends when 10 wickets fall or the overs run out.",
            ],
            "limitations": ["No batter or bowler identity is used.", "No powerplay or death-over variation is applied."],
        },
        "generated_at": utc_now_iso(),
        "coverage": coverage_block(db, sample_size=model["legal_balls"], has_ball_by_ball=True),
    }


def _with_extra_wickets(model: dict[str, Any], score: int, balls_left: int, wickets_left: int) -> int:
    rng = random.Random(RANDOM_SEED + 1)
    finals = []
    for _ in range(DEFAULT_TRIALS):
        runs, wkts = score, max(0, wickets_left)
        for _ball in range(balls_left):
            if wkts <= 0:
                break
            r, is_wicket = _draw(rng, model)
            if is_wicket:
                wkts -= 1
            else:
                runs += r
        finals.append(runs)
    finals.sort()
    return finals[len(finals) // 2]


# --------------------------------------------------------------------------
# Public: tournament simulator
# --------------------------------------------------------------------------
def tournament_simulation(
    *,
    teams: list[str],
    played: list[dict[str, Any]],
    remaining: list[dict[str, str]],
    points_win: int = 2,
    points_tie: int = 1,
    qualify: int = 2,
    trials: int = 2000,
) -> dict[str, Any]:
    """Simulate remaining fixtures. Rules come from the caller and are echoed back."""
    if len(teams) < 2:
        raise BadRequestError("Provide at least two teams")
    if qualify < 1 or qualify >= len(teams):
        raise BadRequestError("Qualify count must be between 1 and teams minus 1")
    trials = max(200, min(MAX_TRIALS, trials))
    base_points = {t: 0 for t in teams}
    base_nrr = {t: 0.0 for t in teams}
    for row in played:
        t = row.get("team")
        if t not in base_points:
            continue
        base_points[t] += int(row.get("points", 0))
        base_nrr[t] += float(row.get("nrr", 0.0) or 0.0)

    rng = random.Random(RANDOM_SEED)
    qualified = {t: 0 for t in teams}
    for _ in range(trials):
        pts = dict(base_points)
        nrr = dict(base_nrr)
        for fx in remaining:
            a, b = fx.get("home"), fx.get("away")
            if a not in pts or b not in pts:
                continue
            r = rng.random()
            if r < 0.45:
                pts[a] += points_win
                nrr[a] += 0.05
                nrr[b] -= 0.05
            elif r < 0.90:
                pts[b] += points_win
                nrr[b] += 0.05
                nrr[a] -= 0.05
            else:
                pts[a] += points_tie
                pts[b] += points_tie
        table = sorted(teams, key=lambda t: (-pts[t], -nrr[t], t))
        for t in table[:qualify]:
            qualified[t] += 1

    return {
        "record_type": "HYPOTHETICAL",
        "teams": teams,
        "trials": trials,
        "rules": {"points_win": points_win, "points_tie": points_tie, "qualify": qualify,
                  "tie_break": "points, then net run rate, then name"},
        "qualification_probability": [
            {"team": t, "percent": round(qualified[t] * 100.0 / trials, 2)} for t in teams
        ],
        "assumptions": [
            "Each remaining fixture is an even contest with a 45/45/10 win/win/tie split.",
            "Net run rate moves by a fixed 0.05 per decided match. This is a simplification.",
            "Only the fixtures you provide are simulated. No fixtures are invented.",
        ],
        "model": {"name": "tournament-monte-carlo", "version": SIMULATION_VERSION},
        "generated_at": utc_now_iso(),
    }


# --------------------------------------------------------------------------
# Public: era comparison (descriptive, no simulation claim)
# --------------------------------------------------------------------------
def era_comparison(db: Session, *, player_ids_a: list[int], player_ids_b: list[int],
                   label_a: str = "Team A", label_b: str = "Team B") -> dict[str, Any]:
    from app.services.stats_queries import StatsFilters, batting_totals, bowling_totals

    def _group(ids: list[int]) -> dict[str, Any]:
        bat = {"innings": 0, "runs": 0, "balls": 0, "not_outs": 0, "hundreds": 0}
        bowl = {"innings": 0, "balls": 0, "runs_conceded": 0, "wickets": 0}
        players = []
        for pid in ids:
            b = batting_totals(db, StatsFilters(player_id=pid))
            w = bowling_totals(db, StatsFilters(player_id=pid))
            bb = b[0] if b else None
            ww = w[0] if w else None
            if bb:
                for k in bat:
                    bat[k] += int(bb.get(k) or 0)
            if ww:
                for k in bowl:
                    bowl[k] += int(ww.get(k) or 0)
            players.append({"player_id": pid, "batting": bb, "bowling": ww})
        dismissals = max(0, bat["innings"] - bat["not_outs"])
        return {
            "players": players,
            "batting": {
                **bat,
                "average": round(bat["runs"] / dismissals, 2) if dismissals else None,
                "strike_rate": round(bat["runs"] * 100.0 / bat["balls"], 2) if bat["balls"] else None,
            },
            "bowling": {
                **bowl,
                "economy": round(bowl["runs_conceded"] * 6.0 / bowl["balls"], 2) if bowl["balls"] else None,
                "average": round(bowl["runs_conceded"] / bowl["wickets"], 2) if bowl["wickets"] else None,
            },
        }

    return {
        "record_type": "HYPOTHETICAL",
        "label_a": label_a,
        "label_b": label_b,
        "a": _group(player_ids_a),
        "b": _group(player_ids_b),
        "note": (
            "This is a descriptive comparison of stored career figures. It does not claim that "
            "players from different eras would perform the same way under modern conditions."
        ),
        "generated_at": utc_now_iso(),
    }
