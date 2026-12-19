"""Player DNA: deep, evidence-backed player intelligence.

Builds on the canonical aggregations in `stats_queries` and `insight_core`.
Nothing here invents a player rating. Every dimension is a stored statistic
with a documented definition, plus an optional display scale that is anchored
to fixed values per format (so two players are drawn on the same axis).

Display scales are presentation only. They are not a rating and are never
summed into a single score.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy import Integer, and_, case, func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import BadRequestError, NotFoundError
from app.models import (
    BattingInnings,
    BowlingInnings,
    Delivery,
    Innings,
    Match,
    Player,
    Team,
    Venue,
    Wicket,
)
from app.services.insight_core import (
    MIN_BALLS_FOR_RATE,
    MIN_INNINGS_FOR_PROFILE,
    batting_phase_split,
    bowling_phase_split,
    coverage_block,
    metric_definitions,
    player_names,
)
from app.services.players import player_summary
from app.services.stats_queries import (
    StatsFilters,
    batting_totals,
    bowling_totals,
)

# Fixed display anchors per format: (value at 0, value at 100).
# Chosen from ordinary professional ranges so the axis is stable across players.
DISPLAY_ANCHORS: dict[str, dict[str, tuple[float, float]]] = {
    "T20": {"strike_rate": (90.0, 180.0), "boundary_percentage": (8.0, 30.0), "average": (10.0, 45.0),
            "dot_ball_percentage": (55.0, 20.0), "economy": (11.0, 5.5), "bowling_strike_rate": (30.0, 12.0)},
    "IT20": {"strike_rate": (80.0, 160.0), "boundary_percentage": (7.0, 28.0), "average": (10.0, 42.0),
             "dot_ball_percentage": (58.0, 22.0), "economy": (10.0, 5.0), "bowling_strike_rate": (32.0, 13.0)},
    "ODI": {"strike_rate": (70.0, 120.0), "boundary_percentage": (5.0, 20.0), "average": (20.0, 60.0),
            "dot_ball_percentage": (60.0, 30.0), "economy": (6.5, 4.0), "bowling_strike_rate": (45.0, 22.0)},
    "ODM": {"strike_rate": (65.0, 110.0), "boundary_percentage": (4.0, 18.0), "average": (18.0, 55.0),
            "dot_ball_percentage": (62.0, 32.0), "economy": (6.0, 3.6), "bowling_strike_rate": (50.0, 24.0)},
}
DEFAULT_ANCHORS = {"strike_rate": (70.0, 130.0), "boundary_percentage": (5.0, 22.0), "average": (18.0, 50.0),
                   "dot_ball_percentage": (60.0, 28.0), "economy": (7.0, 4.0), "bowling_strike_rate": (45.0, 20.0)}

DNA_DIMENSIONS = [
    "strike_rate", "boundary_percentage", "average", "dot_ball_percentage",
    "economy", "bowling_strike_rate",
]


def _scale(value: float | None, key: str, fmt: str | None) -> int | None:
    if value is None:
        return None
    anchors = DISPLAY_ANCHORS.get((fmt or "").upper(), DEFAULT_ANCHORS)
    lo, hi = anchors.get(key, DEFAULT_ANCHORS.get(key, (0.0, 100.0)))
    if hi == lo:
        return None
    pct = (value - lo) * 100.0 / (hi - lo)
    return int(max(0, min(100, round(pct))))


def _get_player(db: Session, player_id: int) -> Player:
    p = db.get(Player, player_id)
    if p is None:
        raise NotFoundError("player", player_id)
    return p


# --------------------------------------------------------------------------
# Situation splits
# --------------------------------------------------------------------------
def _match_totals_subquery(db: Session):
    return (
        select(Innings.match_id.label("match_id"), func.coalesce(func.sum(Innings.total_runs), 0).label("match_runs"))
        .group_by(Innings.match_id)
        .subquery()
    )


def situation_split(db: Session, player_id: int, fmt: str | None = None) -> dict[str, Any]:
    """Batting by match situation. Only situations with stored records appear."""
    conds = [BattingInnings.player_id == player_id]
    if fmt:
        conds.append(BattingInnings.match_type == fmt)

    def _agg(label: str, extra_conds: list[Any]) -> dict[str, Any] | None:
        rows = (
            db.query(
                func.count(BattingInnings.id),
                func.coalesce(func.sum(BattingInnings.runs), 0),
                func.coalesce(func.sum(BattingInnings.balls), 0),
                func.coalesce(func.sum(case((BattingInnings.not_out.is_(True), 1), else_=0)), 0),
                func.coalesce(func.max(BattingInnings.runs), 0),
            )
            .filter(*(conds + extra_conds))
            .first()
        )
        innings = int(rows[0] or 0)
        if not innings:
            return None
        runs, balls, not_outs = int(rows[1]), int(rows[2]), int(rows[3])
        dismissals = max(0, innings - not_outs)
        return {
            "situation": label, "innings": innings, "runs": runs, "balls_faced": balls,
            "not_outs": not_outs,
            "average": round(runs / dismissals, 2) if dismissals else None,
            "strike_rate": round(runs * 100.0 / balls, 2) if balls else None,
            "high_score": int(rows[4] or 0),
        }

    out = []
    for label, extra in [
        ("first_innings", [BattingInnings.innings_number == 1]),
        ("second_innings", [BattingInnings.innings_number == 2]),
    ]:
        item = _agg(label, extra)
        if item:
            out.append(item)

    # Won / lost / drawn-or-tied, from the stored match result.
    for label, cond in [
        ("team_won", Match.winner_team_id == BattingInnings.team_id),
        ("team_lost", and_(Match.winner_team_id.isnot(None), Match.winner_team_id != BattingInnings.team_id)),
        ("no_result_or_tie", Match.winner_team_id.is_(None)),
    ]:
        rows = (
            db.query(
                func.count(BattingInnings.id),
                func.coalesce(func.sum(BattingInnings.runs), 0),
                func.coalesce(func.sum(BattingInnings.balls), 0),
                func.coalesce(func.sum(case((BattingInnings.not_out.is_(True), 1), else_=0)), 0),
            )
            .join(Match, Match.id == BattingInnings.match_id)
            .filter(*(conds + [cond]))
            .first()
        )
        innings = int(rows[0] or 0)
        if not innings:
            continue
        runs, balls, not_outs = int(rows[1]), int(rows[2]), int(rows[3])
        dismissals = max(0, innings - not_outs)
        out.append({
            "situation": label, "innings": innings, "runs": runs, "balls_faced": balls,
            "not_outs": not_outs,
            "average": round(runs / dismissals, 2) if dismissals else None,
            "strike_rate": round(runs * 100.0 / balls, 2) if balls else None,
        })

    # High-scoring and low-scoring matches, relative to the format mean.
    mean_row = (
        db.query(func.avg(Innings.total_runs))
        .join(Match, Match.id == Innings.match_id)
        .filter(Match.match_type == fmt, Innings.innings_number <= 2)
        .first()
        if fmt else db.query(func.avg(Innings.total_runs)).filter(Innings.innings_number <= 2).first()
    )
    mean_total = float(mean_row[0]) if mean_row and mean_row[0] is not None else None
    if mean_total:
        totals = _match_totals_subquery(db)
        for label, cond in [
            ("high_scoring_match", totals.c.match_runs >= mean_total * 2 * 1.15),
            ("low_scoring_match", totals.c.match_runs <= mean_total * 2 * 0.85),
        ]:
            rows = (
                db.query(
                    func.count(BattingInnings.id),
                    func.coalesce(func.sum(BattingInnings.runs), 0),
                    func.coalesce(func.sum(BattingInnings.balls), 0),
                    func.coalesce(func.sum(case((BattingInnings.not_out.is_(True), 1), else_=0)), 0),
                )
                .join(totals, totals.c.match_id == BattingInnings.match_id)
                .filter(*(conds + [cond]))
                .first()
            )
            innings = int(rows[0] or 0)
            if not innings:
                continue
            runs, balls, not_outs = int(rows[1]), int(rows[2]), int(rows[3])
            dismissals = max(0, innings - not_outs)
            out.append({
                "situation": label, "innings": innings, "runs": runs, "balls_faced": balls,
                "not_outs": not_outs,
                "average": round(runs / dismissals, 2) if dismissals else None,
                "strike_rate": round(runs * 100.0 / balls, 2) if balls else None,
                "baseline_note": "Threshold is +/-15% of the mean match total in scope.",
            })
    return {
        "splits": out,
        "definitions": {
            "first_innings": "Innings where the player's team batted first.",
            "second_innings": "Innings where the player's team batted second (chasing).",
            "high_scoring_match": "Match total at least 15% above the mean match total in scope.",
            "low_scoring_match": "Match total at least 15% below the mean match total in scope.",
        },
        "mean_match_total_in_scope": round(mean_total * 2, 1) if mean_total else None,
    }


# --------------------------------------------------------------------------
# Consistency
# --------------------------------------------------------------------------
def consistency(db: Session, player_id: int, fmt: str | None = None) -> dict[str, Any]:
    conds = [BattingInnings.player_id == player_id]
    if fmt:
        conds.append(BattingInnings.match_type == fmt)
    scores = [int(r) for (r,) in db.query(BattingInnings.runs).filter(*conds).all()]
    if not scores:
        return {"innings": 0, "note": "No batting innings in scope."}
    scores_sorted = sorted(scores)
    n = len(scores_sorted)
    mean = sum(scores_sorted) / n
    variance = sum((x - mean) ** 2 for x in scores_sorted) / n
    median = scores_sorted[n // 2] if n % 2 else (scores_sorted[n // 2 - 1] + scores_sorted[n // 2]) / 2
    return {
        "innings": n,
        "mean": round(mean, 2),
        "median": round(median, 2),
        "std_dev": round(variance ** 0.5, 2),
        "scores_30_plus": sum(1 for x in scores_sorted if x >= 30),
        "scores_below_10": sum(1 for x in scores_sorted if x < 10),
        "share_30_plus": round(sum(1 for x in scores_sorted if x >= 30) * 100.0 / n, 2),
        "share_below_10": round(sum(1 for x in scores_sorted if x < 10) * 100.0 / n, 2),
        "note": "Consistency describes the spread of innings scores. It is not a rating.",
    }


# --------------------------------------------------------------------------
# Career timeline
# --------------------------------------------------------------------------
def timeline(db: Session, player_id: int) -> dict[str, Any]:
    batting = (
        db.query(
            func.extract("year", BattingInnings.match_date).label("yr"),
            func.count(BattingInnings.id),
            func.coalesce(func.sum(BattingInnings.runs), 0),
            func.coalesce(func.sum(BattingInnings.balls), 0),
            func.coalesce(func.sum(case((BattingInnings.not_out.is_(True), 1), else_=0)), 0),
            func.coalesce(func.max(BattingInnings.runs), 0),
        )
        .filter(BattingInnings.player_id == player_id)
        .group_by("yr").order_by("yr")
        .all()
    )
    bowling = (
        db.query(
            func.extract("year", BowlingInnings.match_date).label("yr"),
            func.count(BowlingInnings.id),
            func.coalesce(func.sum(BowlingInnings.wickets), 0),
            func.coalesce(func.sum(BowlingInnings.balls), 0),
            func.coalesce(func.sum(BowlingInnings.runs_conceded), 0),
        )
        .filter(BowlingInnings.player_id == player_id)
        .group_by("yr").order_by("yr")
        .all()
    )
    bowl_by_year = {int(r[0]): r for r in bowling if r[0] is not None}
    years = []
    for r in batting:
        if r[0] is None:
            continue
        yr = int(r[0])
        innings, runs, balls, not_outs = int(r[1]), int(r[2]), int(r[3]), int(r[4])
        dismissals = max(0, innings - not_outs)
        b = bowl_by_year.get(yr)
        years.append({
            "year": yr, "batting_innings": innings, "runs": runs, "balls_faced": balls,
            "average": round(runs / dismissals, 2) if dismissals else None,
            "strike_rate": round(runs * 100.0 / balls, 2) if balls else None,
            "high_score": int(r[5] or 0),
            "bowling_innings": int(b[1]) if b else 0,
            "wickets": int(b[2]) if b else 0,
            "economy": round(int(b[4]) * 6.0 / int(b[3]), 2) if b and int(b[3]) else None,
        })
    # Debut and last appearance, plus milestone innings.
    first_bat = db.query(func.min(BattingInnings.match_date)).filter(BattingInnings.player_id == player_id).scalar()
    last_bat = db.query(func.max(BattingInnings.match_date)).filter(BattingInnings.player_id == player_id).scalar()
    first_bowl = db.query(func.min(BowlingInnings.match_date)).filter(BowlingInnings.player_id == player_id).scalar()
    best = (
        db.query(BattingInnings.runs, BattingInnings.not_out, BattingInnings.match_date, BattingInnings.match_id)
        .filter(BattingInnings.player_id == player_id)
        .order_by(BattingInnings.runs.desc(), BattingInnings.match_date.asc())
        .first()
    )
    return {
        "years": years,
        "debut": (first_bat or first_bowl).isoformat() if (first_bat or first_bowl) else None,
        "last_appearance": (last_bat or first_bowl).isoformat() if (last_bat or first_bowl) else None,
        "career_best_innings": (
            {"runs": int(best[0]), "not_out": bool(best[1]),
             "date": best[2].isoformat() if best[2] else None, "match_id": best[3]}
            if best else None
        ),
    }


# --------------------------------------------------------------------------
# Style matchup (only bowlers with a stored bowling style)
# --------------------------------------------------------------------------
def style_matchups(db: Session, player_id: int, fmt: str | None = None) -> dict[str, Any]:
    conds = [Delivery.batter_id == player_id, Player.bowling_style.isnot(None), Player.bowling_style != ""]
    if fmt:
        conds.append(Match.match_type == fmt)
    rows = (
        db.query(
            Player.bowling_style,
            func.count(Delivery.id),
            func.coalesce(func.sum(func.cast(Delivery.is_wide.is_(False), Integer)), 0),
            func.coalesce(func.sum(Delivery.batter_runs), 0),
            func.count(func.distinct(Delivery.bowler_id)),
        )
        .join(Player, Player.id == Delivery.bowler_id)
        .join(Match, Match.id == Delivery.match_id)
        .filter(*conds)
        .group_by(Player.bowling_style)
        .all()
    )
    out = []
    for style, dels, balls, runs, bowlers in rows:
        b, r = int(balls or 0), int(runs or 0)
        if b < MIN_BALLS_FOR_RATE:
            continue
        out.append({
            "bowling_style": style, "deliveries": int(dels), "balls_faced": b, "runs": r,
            "bowlers_faced": int(bowlers),
            "strike_rate": round(r * 100.0 / b, 2) if b else None,
        })
    out.sort(key=lambda x: -x["balls_faced"])
    return {
        "styles": out,
        "coverage_note": (
            "Only bowlers with a stored bowling style are counted. Many players have no style "
            "record, so this table covers a subset of deliveries."
        ),
        "minimum_balls": MIN_BALLS_FOR_RATE,
    }


# --------------------------------------------------------------------------
# Main payload
# --------------------------------------------------------------------------
def player_dna(db: Session, player_id: int, fmt: str | None = None) -> dict[str, Any]:
    p = _get_player(db, player_id)
    f = StatsFilters(player_id=player_id, format=fmt)
    bat_rows = batting_totals(db, f)
    bowl_rows = bowling_totals(db, f)
    bat = bat_rows[0] if bat_rows and bat_rows[0]["innings"] > 0 else None
    bowl = bowl_rows[0] if bowl_rows and bowl_rows[0]["innings"] > 0 else None

    # Venue / opposition / season splits reuse the existing aggregation path.
    by_venue = batting_totals(db, f, group_by="venue")
    by_opponent = batting_totals(db, f, group_by="opponent")
    names_v = {v.id: v.name for v in db.query(Venue).all()}
    names_t = {t.id: t.name for t in db.query(Team).all()}

    def _named(rows: list[dict[str, Any]], mapping: dict[int, str]) -> list[dict[str, Any]]:
        out = []
        for r in rows:
            key = r.get("group_key")
            if key is None:
                continue
            item = dict(r)
            item["name"] = mapping.get(int(key), str(key))
            item.pop("group_key", None)
            out.append(item)
        return out

    phases_bat = batting_phase_split(db, player_id, fmt)
    phases_bowl = bowling_phase_split(db, player_id, fmt)
    consistency_block = consistency(db, player_id, fmt)
    situations = situation_split(db, player_id, fmt)
    career = timeline(db, player_id)
    styles = style_matchups(db, player_id, fmt)

    # Display scales (presentation only, documented anchors).
    dims = []
    if bat:
        dims.extend([
            {"dimension": "strike_rate", "value": bat["strike_rate"], "scale": _scale(bat["strike_rate"], "strike_rate", fmt)},
            {"dimension": "boundary_percentage", "value": bat["boundary_percentage"], "scale": _scale(bat["boundary_percentage"], "boundary_percentage", fmt)},
            {"dimension": "average", "value": bat["average"], "scale": _scale(bat["average"], "average", fmt)},
            {"dimension": "dot_ball_percentage", "value": bat["dot_ball_percentage"], "scale": _scale(bat["dot_ball_percentage"], "dot_ball_percentage", fmt)},
        ])
    if bowl:
        dims.extend([
            {"dimension": "economy", "value": bowl["economy"], "scale": _scale(bowl["economy"], "economy", fmt)},
            {"dimension": "bowling_strike_rate", "value": bowl["strike_rate"], "scale": _scale(bowl["strike_rate"], "bowling_strike_rate", fmt)},
        ])

    return {
        "player": player_summary(p),
        "format": fmt,
        "record_type": "OFFICIAL",
        "career": {"batting": bat, "bowling": bowl},
        "dna": {
            "dimensions": dims,
            "scale_note": (
                "Each axis uses a fixed per-format anchor so players share one scale. "
                "The scale is a display aid, not a rating. No overall score is produced."
            ),
            "anchors": DISPLAY_ANCHORS.get((fmt or "").upper(), DEFAULT_ANCHORS),
        },
        "situations": situations,
        "consistency": consistency_block,
        "phase_batting": phases_bat,
        "phase_bowling": phases_bowl,
        "by_venue": _named(by_venue, names_v),
        "by_opponent": _named(by_opponent, names_t),
        "by_year": career["years"],
        "timeline": career,
        "style_matchups": styles,
        "metric_definitions": metric_definitions([
            "runs", "batting_average", "strike_rate", "boundary_percentage", "dot_ball_percentage",
            "economy", "bowling_average", "bowling_strike_rate", "phase_runs", "phase_economy",
        ]),
        "coverage": coverage_block(
            db,
            sample_size=(bat["innings"] if bat else 0) + (bowl["innings"] if bowl else 0),
            note=(
                "Ball-by-ball phases and style matchups need delivery data, which starts in 2002. "
                "Earlier matches contribute scorecard totals only."
            ),
        ),
        "minimum_sample_note": {
            "innings_for_rate_metrics": MIN_INNINGS_FOR_PROFILE,
            "balls_for_style_matchup": MIN_BALLS_FOR_RATE,
        },
    }


def compare_dna(db: Session, player_ids: list[int], fmt: str | None = None) -> dict[str, Any]:
    ids = list(dict.fromkeys(int(i) for i in player_ids))
    if len(ids) < 2:
        raise BadRequestError("Provide at least two player ids")
    if len(ids) > 4:
        raise BadRequestError("Compare at most four players at once")
    entries = []
    for pid in ids:
        dna = player_dna(db, pid, fmt)
        entries.append({
            "player": dna["player"],
            "career": dna["career"],
            "dna": dna["dna"]["dimensions"],
            "consistency": dna["consistency"],
            "situations": dna["situations"]["splits"],
        })
    return {
        "format": fmt,
        "record_type": "OFFICIAL",
        "players": entries,
        "note": (
            "Compare like with like. Cross-format comparisons use different scales; "
            "read innings counts and coverage before comparing averages."
        ),
        "coverage": coverage_block(db, note="Each player's figures use the same filters and engine version."),
    }
