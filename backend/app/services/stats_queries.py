"""Reusable statistical queries over stored innings records.

Every number returned by the API comes from these functions, which aggregate
the normalized records (batting_innings, bowling_innings, deliveries, matches).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import Integer, and_, case, cast, func, or_, select
from sqlalchemy.orm import Session

from app.models import (
    BattingInnings,
    BowlingInnings,
    Competition,
    CompetitionSeason,
    Delivery,
    Innings,
    Match,
    Player,
    Team,
    Venue,
    Wicket,
)
from app.services.matches import _league_competition_ids, _parse_categories
from app.statistics.engine import (
    batting_average,
    bowling_average,
    bowling_strike_rate,
    economy_rate,
    phase_for_over,
    phases_for_format,
    strike_rate,
)


@dataclass
class StatsFilters:
    player_id: int | None = None
    format: str | None = None
    gender: str | None = None
    competition_id: int | None = None
    season: str | None = None
    team_id: int | None = None
    opponent_id: int | None = None
    venue_id: int | None = None
    date_from: date | None = None
    date_to: date | None = None
    team_type: str | None = None
    category: str | None = None


def match_category_conditions(category: str | None) -> list[Any]:
    """SQL conditions on Match for a match category: international, league or domestic."""
    codes = _parse_categories(category)
    if not codes:
        return []
    league_ids = _league_competition_ids()
    parts: list[Any] = []
    for code in codes:
        if code == "international":
            parts.append(Match.team_type == "international")
        elif code == "league":
            parts.append(and_(Match.team_type == "club", Match.competition_id.in_(league_ids)))
        else:
            parts.append(and_(Match.team_type == "club", Match.competition_id.not_in(league_ids)))
    return [parts[0]] if len(parts) == 1 else [or_(*parts)]


def _needs_match_join(f: StatsFilters) -> bool:
    return f.season is not None or f.team_type is not None or f.category is not None


def _innings_conditions(model, f: StatsFilters, need_match_join: bool) -> list[Any]:
    conds: list[Any] = []
    if f.player_id is not None:
        conds.append(model.player_id == f.player_id)
    if f.format:
        conds.append(model.match_type == f.format)
    if f.gender:
        conds.append(model.gender == f.gender)
    if f.competition_id is not None:
        conds.append(model.competition_id == f.competition_id)
    if f.venue_id is not None:
        conds.append(model.venue_id == f.venue_id)
    if f.team_id is not None:
        conds.append(model.team_id == f.team_id)
    if f.opponent_id is not None:
        conds.append(model.opponent_team_id == f.opponent_id)
    if f.date_from is not None:
        conds.append(model.match_date >= f.date_from)
    if f.date_to is not None:
        conds.append(model.match_date <= f.date_to)
    if need_match_join:
        if f.season is not None:
            conds.append(Match.season == f.season)
        if f.team_type is not None:
            conds.append(Match.team_type == f.team_type)
        if f.category is not None:
            conds.extend(match_category_conditions(f.category))
    return conds


def _group_column(group_by: str):
    return {
        "format": BattingInnings.match_type,
        "competition": BattingInnings.competition_id,
        "venue": BattingInnings.venue_id,
        "opponent": BattingInnings.opponent_team_id,
        "team": BattingInnings.team_id,
        "season": Match.season,
        "gender": BattingInnings.gender,
    }.get(group_by)


def _group_column_bowling(group_by: str):
    return {
        "format": BowlingInnings.match_type,
        "competition": BowlingInnings.competition_id,
        "venue": BowlingInnings.venue_id,
        "opponent": BowlingInnings.opponent_team_id,
        "team": BowlingInnings.team_id,
        "season": Match.season,
        "gender": BowlingInnings.gender,
    }.get(group_by)


# --------------------------------------------------------------------------
# Batting
# --------------------------------------------------------------------------
def batting_agg_columns():
    return [
        func.count(BattingInnings.id).label("innings"),
        func.coalesce(func.sum(BattingInnings.runs), 0).label("runs"),
        func.coalesce(func.sum(BattingInnings.balls), 0).label("balls"),
        func.coalesce(func.sum(BattingInnings.fours), 0).label("fours"),
        func.coalesce(func.sum(BattingInnings.sixes), 0).label("sixes"),
        func.coalesce(func.sum(BattingInnings.dots), 0).label("dots"),
        func.coalesce(func.sum(case((BattingInnings.not_out.is_(True), 1), else_=0)), 0).label("not_outs"),
        func.coalesce(func.max(BattingInnings.runs), 0).label("high_score"),
        func.coalesce(func.sum(case((and_(BattingInnings.runs >= 50, BattingInnings.runs < 100), 1), else_=0)), 0).label("fifties"),
        func.coalesce(func.sum(case((BattingInnings.runs >= 100, 1), else_=0)), 0).label("hundreds"),
        func.coalesce(func.sum(case((and_(BattingInnings.runs >= 30, BattingInnings.runs < 50), 1), else_=0)), 0).label("thirties"),
        func.coalesce(func.sum(case((and_(BattingInnings.runs == 0, BattingInnings.not_out.is_(False)), 1), else_=0)), 0).label("ducks"),
        func.coalesce(func.sum(case((BattingInnings.runs < 100, 1), else_=0)), 0).label("_under_100"),
    ]


def format_batting(row: Any, high_score_not_out: bool | None = None) -> dict[str, Any]:
    innings = int(row.innings or 0)
    runs = int(row.runs or 0)
    balls = int(row.balls or 0)
    not_outs = int(row.not_outs or 0)
    dismissals = innings - not_outs
    high = int(row.high_score or 0)
    fours, sixes, dots = int(row.fours or 0), int(row.sixes or 0), int(row.dots or 0)
    out = {
        "innings": innings, "runs": runs, "balls_faced": balls, "not_outs": not_outs,
        "dismissals": dismissals, "average": batting_average(runs, dismissals),
        "strike_rate": strike_rate(runs, balls), "fours": fours, "sixes": sixes,
        "high_score": high, "high_score_not_out": bool(high_score_not_out) if high_score_not_out is not None else None,
        "thirties": int(row.thirties or 0), "fifties": int(row.fifties or 0),
        "hundreds": int(row.hundreds or 0), "ducks": int(row.ducks or 0),
        "dots": dots, "dot_ball_percentage": round(dots * 100.0 / balls, 2) if balls else None,
        "boundary_percentage": round((fours * 4 + sixes * 6) * 100.0 / runs, 2) if runs else None,
    }
    return out


def highest_score_detail(db: Session, f: StatsFilters) -> dict[str, Any] | None:
    conds = _innings_conditions(BattingInnings, f, True)
    stmt = select(BattingInnings.runs, BattingInnings.not_out, BattingInnings.balls, BattingInnings.match_date)
    if _needs_match_join(f):
        stmt = stmt.join(Match, Match.id == BattingInnings.match_id)
    stmt = stmt.where(*conds).order_by(BattingInnings.runs.desc(), BattingInnings.not_out.desc(), BattingInnings.balls.asc()).limit(1)
    row = db.execute(stmt).first()
    if row is None:
        return None
    return {"score": "{}*".format(row.runs) if row.not_out else str(row.runs), "runs": row.runs,
            "balls": row.balls, "not_out": row.not_out, "date": row.match_date.isoformat() if row.match_date else None}


def batting_totals(db: Session, f: StatsFilters, group_by: str | None = None,
                   having: Any | None = None, order_by: Any | None = None, limit: int | None = None,
                   min_balls: int | None = None) -> list[dict[str, Any]]:
    need_join = _needs_match_join(f) or group_by == "season"
    conds = _innings_conditions(BattingInnings, f, need_join)
    cols = batting_agg_columns()
    stmt = select(*cols)
    if need_join:
        stmt = stmt.join(Match, Match.id == BattingInnings.match_id)
    gcol = _group_column(group_by) if group_by else None
    if gcol is not None:
        stmt = stmt.add_columns(gcol.label("group_key")).group_by(gcol)
    else:
        stmt = stmt.add_columns(func.count(BattingInnings.player_id.distinct()).label("players_count"))
    if conds:
        stmt = stmt.where(*conds)
    if min_balls and group_by != "player" and f.player_id is None:
        stmt = stmt.having(func.coalesce(func.sum(BattingInnings.balls), 0) >= min_balls)
    if having is not None:
        stmt = stmt.having(having)
    if order_by is not None:
        stmt = stmt.order_by(order_by)
    if limit:
        stmt = stmt.limit(limit)
    rows = db.execute(stmt).all()
    results = []
    for r in rows:
        item = format_batting(r)
        if gcol is not None:
            item["group_key"] = r.group_key
        results.append(item)
    # highest score detail per single-row result
    if group_by is None and f.player_id is not None and results:
        hs = highest_score_detail(db, f)
        if hs:
            results[0]["high_score"] = hs["runs"]
            results[0]["high_score_not_out"] = hs["not_out"]
            results[0]["highest_score_text"] = hs["score"]
    return results


# --------------------------------------------------------------------------
# Bowling
# --------------------------------------------------------------------------
def bowling_agg_columns():
    return [
        func.count(BowlingInnings.id).label("innings"),
        func.coalesce(func.sum(BowlingInnings.balls), 0).label("balls"),
        func.coalesce(func.sum(BowlingInnings.runs_conceded), 0).label("runs_conceded"),
        func.coalesce(func.sum(BowlingInnings.wickets), 0).label("wickets"),
        func.coalesce(func.sum(BowlingInnings.maidens), 0).label("maidens"),
        func.coalesce(func.sum(BowlingInnings.dots), 0).label("dots"),
        func.coalesce(func.sum(BowlingInnings.wides), 0).label("wides"),
        func.coalesce(func.sum(BowlingInnings.noballs), 0).label("noballs"),
        func.coalesce(func.sum(BowlingInnings.fours_conceded), 0).label("fours_conceded"),
        func.coalesce(func.sum(BowlingInnings.sixes_conceded), 0).label("sixes_conceded"),
        func.coalesce(func.sum(case((BowlingInnings.wickets >= 3, 1), else_=0)), 0).label("three_wicket_hauls"),
        func.coalesce(func.sum(case((BowlingInnings.wickets >= 5, 1), else_=0)), 0).label("five_wicket_hauls"),
    ]


def format_bowling(row: Any) -> dict[str, Any]:
    balls = int(row.balls or 0)
    runs = int(row.runs_conceded or 0)
    wickets = int(row.wickets or 0)
    dots = int(row.dots or 0)
    from app.statistics.engine import balls_to_overs
    return {
        "innings": int(row.innings or 0), "balls": balls, "overs": balls_to_overs(balls),
        "runs_conceded": runs, "wickets": wickets, "maidens": int(row.maidens or 0),
        "average": bowling_average(runs, wickets), "economy": economy_rate(runs, balls),
        "strike_rate": bowling_strike_rate(balls, wickets),
        "dots": dots, "dot_ball_percentage": round(dots * 100.0 / balls, 2) if balls else None,
        "wides": int(row.wides or 0), "noballs": int(row.noballs or 0),
        "fours_conceded": int(row.fours_conceded or 0), "sixes_conceded": int(row.sixes_conceded or 0),
        "three_wicket_hauls": int(row.three_wicket_hauls or 0), "five_wicket_hauls": int(row.five_wicket_hauls or 0),
        "boundary_conceded_percentage": round(
            (int(row.fours_conceded or 0) * 4 + int(row.sixes_conceded or 0) * 6) * 100.0 / runs, 2) if runs else None,
    }


def best_bowling_detail(db: Session, f: StatsFilters) -> dict[str, Any] | None:
    conds = _innings_conditions(BowlingInnings, f, True)
    stmt = select(BowlingInnings.wickets, BowlingInnings.runs_conceded, BowlingInnings.balls, BowlingInnings.match_date)
    if _needs_match_join(f):
        stmt = stmt.join(Match, Match.id == BowlingInnings.match_id)
    stmt = stmt.where(*conds).order_by(BowlingInnings.wickets.desc(), BowlingInnings.runs_conceded.asc()).limit(1)
    row = db.execute(stmt).first()
    if row is None:
        return None
    from app.statistics.engine import balls_to_overs
    return {"figures": f"{row.wickets}/{row.runs_conceded}", "wickets": row.wickets, "runs_conceded": row.runs_conceded,
            "overs": balls_to_overs(row.balls), "date": row.match_date.isoformat() if row.match_date else None}


def bowling_totals(db: Session, f: StatsFilters, group_by: str | None = None,
                   having: Any | None = None, order_by: Any | None = None, limit: int | None = None,
                   min_balls: int | None = None) -> list[dict[str, Any]]:
    need_join = _needs_match_join(f) or group_by == "season"
    conds = _innings_conditions(BowlingInnings, f, need_join)
    cols = bowling_agg_columns()
    stmt = select(*cols)
    if need_join:
        stmt = stmt.join(Match, Match.id == BowlingInnings.match_id)
    gcol = _group_column_bowling(group_by) if group_by else None
    if gcol is not None:
        stmt = stmt.add_columns(gcol.label("group_key")).group_by(gcol)
    else:
        stmt = stmt.add_columns(func.count(BowlingInnings.player_id.distinct()).label("players_count"))
    if conds:
        stmt = stmt.where(*conds)
    if min_balls and f.player_id is None:
        stmt = stmt.having(func.coalesce(func.sum(BowlingInnings.balls), 0) >= min_balls)
    if having is not None:
        stmt = stmt.having(having)
    if order_by is not None:
        stmt = stmt.order_by(order_by)
    if limit:
        stmt = stmt.limit(limit)
    rows = db.execute(stmt).all()
    results = []
    for r in rows:
        item = format_bowling(r)
        if gcol is not None:
            item["group_key"] = r.group_key
        results.append(item)
    if group_by is None and f.player_id is not None and results:
        best = best_bowling_detail(db, f)
        if best:
            results[0]["best_bowling"] = best["figures"]
            results[0]["best_bowling_detail"] = best
    return results


# --------------------------------------------------------------------------
# Leaders (group by player)
# --------------------------------------------------------------------------
# Average and strike-rate leaderboards need a minimum number of innings so a
# single big innings cannot top the list.
RATE_METRIC_MIN_INNINGS = 20


def _qualifying_min_innings(metric: str, min_balls: int | None, min_innings: int | None) -> int:
    if min_innings is not None:
        return min_innings
    if metric in ("average", "strike_rate") and not min_balls:
        return RATE_METRIC_MIN_INNINGS
    return 1


def batting_leaders(db: Session, f: StatsFilters, metric: str, limit: int = 20,
                    min_balls: int | None = None, min_innings: int | None = None) -> list[dict[str, Any]]:
    min_innings = _qualifying_min_innings(metric, min_balls, min_innings)
    cols = batting_agg_columns()
    need_join = _needs_match_join(f)
    conds = _innings_conditions(BattingInnings, f, need_join)
    stmt = select(BattingInnings.player_id.label("player_id"), *cols, func.max(BattingInnings.match_date).label("last_date"))
    if need_join:
        stmt = stmt.join(Match, Match.id == BattingInnings.match_id)
    stmt = stmt.group_by(BattingInnings.player_id)
    if conds:
        stmt = stmt.where(*conds)
    runs = func.coalesce(func.sum(BattingInnings.runs), 0)
    balls = func.coalesce(func.sum(BattingInnings.balls), 0)
    innings = func.count(BattingInnings.id)
    not_outs = func.coalesce(func.sum(case((BattingInnings.not_out.is_(True), 1), else_=0)), 0)
    dismissals = innings - not_outs
    if min_balls:
        stmt = stmt.having(balls >= min_balls)
    if min_innings > 1:
        stmt = stmt.having(innings >= min_innings)
    if metric == "runs":
        stmt = stmt.order_by(runs.desc(), func.coalesce(func.max(BattingInnings.runs), 0).desc())
    elif metric == "average":
        stmt = stmt.having(dismissals > 0).order_by((cast(runs, Integer) * 1.0 / dismissals).desc())
    elif metric == "strike_rate":
        stmt = stmt.having(balls > 0).order_by((cast(runs, Integer) * 100.0 / balls).desc())
    elif metric == "high_score":
        stmt = stmt.order_by(func.coalesce(func.max(BattingInnings.runs), 0).desc())
    elif metric == "hundreds":
        stmt = stmt.order_by(func.coalesce(func.sum(case((BattingInnings.runs >= 100, 1), else_=0)), 0).desc(), runs.desc())
    elif metric == "fifties":
        stmt = stmt.order_by(func.coalesce(func.sum(case((BattingInnings.runs >= 50, 1), else_=0)), 0).desc(), runs.desc())
    elif metric == "sixes":
        stmt = stmt.order_by(func.coalesce(func.sum(BattingInnings.sixes), 0).desc(), runs.desc())
    elif metric == "fours":
        stmt = stmt.order_by(func.coalesce(func.sum(BattingInnings.fours), 0).desc(), runs.desc())
    elif metric == "ducks":
        stmt = stmt.order_by(func.coalesce(func.sum(case((and_(BattingInnings.runs == 0, BattingInnings.not_out.is_(False)), 1), else_=0)), 0).desc())
    else:
        raise ValueError(f"unknown batting metric: {metric}")
    stmt = stmt.limit(limit)
    rows = db.execute(stmt).all()
    names = _player_names(db, [r.player_id for r in rows])
    out = []
    for rank, r in enumerate(rows, start=1):
        item = format_batting(r)
        item.update({"rank": rank, "player_id": r.player_id, "player_name": names.get(r.player_id, "Unknown")})
        hs = highest_score_detail(db, StatsFilters(**{**f.__dict__, "player_id": r.player_id}))
        if hs:
            item["high_score"] = hs["runs"]
            item["high_score_not_out"] = hs["not_out"]
            item["highest_score_text"] = hs["score"]
        out.append(item)
    return out


def bowling_leaders(db: Session, f: StatsFilters, metric: str, limit: int = 20,
                    min_balls: int | None = None, min_innings: int | None = None) -> list[dict[str, Any]]:
    min_innings = _qualifying_min_innings(metric, min_balls, min_innings)
    cols = bowling_agg_columns()
    need_join = _needs_match_join(f)
    conds = _innings_conditions(BowlingInnings, f, need_join)
    stmt = select(BowlingInnings.player_id.label("player_id"), *cols)
    if need_join:
        stmt = stmt.join(Match, Match.id == BowlingInnings.match_id)
    stmt = stmt.group_by(BowlingInnings.player_id)
    if conds:
        stmt = stmt.where(*conds)
    balls = func.coalesce(func.sum(BowlingInnings.balls), 0)
    runs = func.coalesce(func.sum(BowlingInnings.runs_conceded), 0)
    wickets = func.coalesce(func.sum(BowlingInnings.wickets), 0)
    innings = func.count(BowlingInnings.id)
    if min_balls:
        stmt = stmt.having(balls >= min_balls)
    if min_innings > 1:
        stmt = stmt.having(innings >= min_innings)
    if metric == "wickets":
        stmt = stmt.order_by(wickets.desc(), runs.asc())
    elif metric == "economy":
        stmt = stmt.having(balls > 0).order_by((cast(runs, Integer) * 600.0 / balls).asc())
    elif metric == "average":
        stmt = stmt.having(wickets > 0).order_by((cast(runs, Integer) * 1.0 / wickets).asc())
    elif metric == "strike_rate":
        stmt = stmt.having(wickets > 0).order_by((cast(balls, Integer) * 1.0 / wickets).asc())
    elif metric == "maidens":
        stmt = stmt.order_by(func.coalesce(func.sum(BowlingInnings.maidens), 0).desc())
    elif metric == "dots":
        stmt = stmt.order_by(func.coalesce(func.sum(BowlingInnings.dots), 0).desc())
    elif metric == "best_innings":
        # Order by the best single-innings figures using a correlated subquery
        best_w = select(func.max(BowlingInnings.wickets)).where(BowlingInnings.player_id == BowlingInnings.player_id).correlate(BowlingInnings).scalar_subquery()
        stmt = stmt.order_by(wickets.desc(), func.max(BowlingInnings.wickets).desc(), func.min(BowlingInnings.runs_conceded).asc())
    else:
        raise ValueError(f"unknown bowling metric: {metric}")
    stmt = stmt.limit(limit)
    rows = db.execute(stmt).all()
    names = _player_names(db, [r.player_id for r in rows])
    out = []
    for rank, r in enumerate(rows, start=1):
        item = format_bowling(r)
        item.update({"rank": rank, "player_id": r.player_id, "player_name": names.get(r.player_id, "Unknown")})
        if metric == "best_innings":
            detail = best_bowling_detail(db, StatsFilters(player_id=r.player_id, format=f.format, gender=f.gender,
                                                          competition_id=f.competition_id, season=f.season,
                                                          venue_id=f.venue_id, date_from=f.date_from, date_to=f.date_to,
                                                          category=f.category))
            item["best_bowling"] = detail["figures"] if detail else None
        out.append(item)
    return out


def _player_names(db: Session, ids: list[int]) -> dict[int, str]:
    if not ids:
        return {}
    rows = db.query(Player.id, Player.full_name, Player.name).filter(Player.id.in_(ids)).all()
    return {int(pid): ((full or "").strip() or (short or "").strip()) for pid, full, short in rows if ((full or "").strip() or (short or "").strip())}


# --------------------------------------------------------------------------
# Phase analysis (delivery level)
# --------------------------------------------------------------------------
def _phase_conditions(f: StatsFilters, phase: str | None):
    conds: list[Any] = []
    if f.format:
        conds.append(Match.match_type == f.format)
    if f.gender:
        conds.append(Match.gender == f.gender)
    if f.competition_id is not None:
        conds.append(Match.competition_id == f.competition_id)
    if f.season is not None:
        conds.append(Match.season == f.season)
    if f.venue_id is not None:
        conds.append(Match.venue_id == f.venue_id)
    if f.date_from is not None:
        conds.append(Match.match_date >= f.date_from)
    if f.date_to is not None:
        conds.append(Match.match_date <= f.date_to)
    if f.team_type is not None:
        conds.append(Match.team_type == f.team_type)
    if f.category is not None:
        conds.extend(match_category_conditions(f.category))
    return conds


def _phase_bounds_for_format(match_type: str, phase: str) -> tuple[int, int] | None:
    ranges = phases_for_format(match_type)
    if not ranges:
        return None
    for name, start, end in ranges:
        if name == phase:
            return start, (end if end is not None else 10_000)
    return None


def phase_supported_formats() -> list[str]:
    return ["T20", "ODI", "ODM", "ITA"]


def phase_batting_leaders(db: Session, f: StatsFilters, phase: str, metric: str, limit: int = 20,
                          min_balls: int = 30) -> list[dict[str, Any]]:
    """Batting leaders inside a phase (powerplay/middle/death). RequIRES a limited-overs format filter."""
    if not f.format:
        raise ValueError("phase analysis needs a limited-overs format (T20 or ODI)")
    bounds = _phase_bounds_for_format(f.format, phase)
    if bounds is None:
        raise ValueError(f"phase {phase!r} is not defined for format {f.format!r}")
    start, end = bounds
    conds = _phase_conditions(f, phase) + [
        Match.match_type == f.format,
        Delivery.innings_number <= 2,
        Match.match_type == Match.match_type,
        or_(Wicket.id.is_(None), Wicket.kind.notin_(["retired hurt", "retired not out"])),
    ]
    if f.player_id is not None:
        conds.append(Delivery.batter_id == f.player_id)
    if f.opponent_id is not None:
        conds.append(or_(Match.team1_id == f.opponent_id, Match.team2_id == f.opponent_id))
    # over bounds depend on the format (T20 vs ODI have different ranges)
    over_cond = and_(Delivery.over_number >= start, Delivery.over_number <= end)
    if f.format.upper() in ("T20", "ITA"):
        over_cond = and_(Delivery.over_number >= start, Delivery.over_number <= min(end, 19))
    elif f.format.upper() in ("ODI", "ODM"):
        over_cond = and_(Delivery.over_number >= start, Delivery.over_number <= min(end, 49))
    conds.append(over_cond)
    legal_ball = case((and_(Delivery.is_wide.is_(False), Delivery.is_noball.is_(False)), 1), else_=0)
    faced = case((Delivery.is_wide.is_(False), 1), else_=0)
    dismissed = case((Wicket.id.isnot(None), 1), else_=0)
    stmt = (
        select(
            Delivery.batter_id.label("player_id"),
            func.coalesce(func.sum(Delivery.batter_runs), 0).label("runs"),
            func.coalesce(func.sum(faced), 0).label("balls"),
            func.coalesce(func.sum(case((Delivery.batter_runs == 4, 1), else_=0)), 0).label("fours"),
            func.coalesce(func.sum(case((Delivery.batter_runs == 6, 1), else_=0)), 0).label("sixes"),
            func.coalesce(func.sum(dismissed), 0).label("dismissals"),
            func.count(Delivery.id).label("deliveries"),
        )
        .select_from(Delivery)
        .join(Match, Match.id == Delivery.match_id)
        .outerjoin(Wicket, and_(Wicket.innings_id == Delivery.innings_id, Wicket.over_number == Delivery.over_number,
                                Wicket.ball_in_over == Delivery.ball_in_over, Wicket.player_out_id == Delivery.batter_id))
        .where(*conds)
        .group_by(Delivery.batter_id)
        .having(func.coalesce(func.sum(faced), 0) >= min_balls)
    )
    runs, balls = func.coalesce(func.sum(Delivery.batter_runs), 0), func.coalesce(func.sum(faced), 0)
    if metric == "runs":
        stmt = stmt.order_by(runs.desc())
    elif metric == "strike_rate":
        stmt = stmt.order_by((cast(runs, Integer) * 100.0 / balls).desc())
    elif metric == "sixes":
        stmt = stmt.order_by(func.coalesce(func.sum(case((Delivery.batter_runs == 6, 1), else_=0)), 0).desc(), runs.desc())
    elif metric == "boundaries":
        stmt = stmt.order_by(func.coalesce(func.sum(case((Delivery.batter_runs.in_([4, 6]), 1), else_=0)), 0).desc())
    else:
        raise ValueError(f"unknown phase batting metric: {metric}")
    rows = db.execute(stmt.limit(limit)).all()
    names = _player_names(db, [r.player_id for r in rows])
    out = []
    for rank, r in enumerate(rows, start=1):
        item = {
            "rank": rank, "player_id": r.player_id, "player_name": names.get(r.player_id, "Unknown"),
            "phase": phase, "format": f.format, "runs": int(r.runs), "balls_faced": int(r.balls),
            "fours": int(r.fours), "sixes": int(r.sixes), "dismissals": int(r.dismissals),
            "strike_rate": strike_rate(int(r.runs), int(r.balls)),
        }
        out.append(item)
    return out


def phase_bowling_leaders(db: Session, f: StatsFilters, phase: str, metric: str, limit: int = 20,
                          min_balls: int = 30) -> list[dict[str, Any]]:
    if not f.format:
        raise ValueError("phase analysis needs a limited-overs format (T20 or ODI)")
    bounds = _phase_bounds_for_format(f.format, phase)
    if bounds is None:
        raise ValueError(f"phase {phase!r} is not defined for format {f.format!r}")
    start, end = bounds
    if f.format.upper() in ("T20", "ITA"):
        end = min(end, 19)
    elif f.format.upper() in ("ODI", "ODM"):
        end = min(end, 49)
    conds = _phase_conditions(f, phase) + [
        Match.match_type == f.format,
        Delivery.innings_number <= 2,
        Delivery.over_number >= start,
        Delivery.over_number <= end,
    ]
    if f.player_id is not None:
        conds.append(Delivery.bowler_id == f.player_id)
    if f.opponent_id is not None:
        conds.append(or_(Match.team1_id == f.opponent_id, Match.team2_id == f.opponent_id))
    is_legal = case((Delivery.is_legal.is_(True), 1), else_=0)
    wide_runs = func.coalesce(Delivery.extras["wides"].as_integer(), 0)
    noball_runs = func.coalesce(Delivery.extras["noballs"].as_integer(), 0)
    conceded = Delivery.batter_runs + wide_runs + noball_runs
    stmt = (
        select(
            Delivery.bowler_id.label("player_id"),
            func.coalesce(func.sum(is_legal), 0).label("balls"),
            func.coalesce(func.sum(conceded), 0).label("runs_conceded"),
            func.coalesce(func.sum(Wicket.id.isnot(None).cast(Integer)), 0).label("wickets"),
            func.coalesce(func.sum(case((and_(Delivery.is_legal.is_(True), conceded == 0), 1), else_=0)), 0).label("dots"),
            func.count(Delivery.id).label("deliveries"),
        )
        .select_from(Delivery)
        .join(Match, Match.id == Delivery.match_id)
        .outerjoin(Wicket, and_(Wicket.innings_id == Delivery.innings_id, Wicket.over_number == Delivery.over_number,
                                Wicket.ball_in_over == Delivery.ball_in_over, Wicket.batter_credited.is_(True)))
        .where(*conds)
        .group_by(Delivery.bowler_id)
        .having(func.coalesce(func.sum(is_legal), 0) >= min_balls)
    )
    balls = func.coalesce(func.sum(is_legal), 0)
    wkts = func.coalesce(func.sum(Wicket.id.isnot(None).cast(Integer)), 0)
    runs = func.coalesce(func.sum(conceded), 0)
    if metric == "wickets":
        stmt = stmt.order_by(wkts.desc(), runs.asc())
    elif metric == "economy":
        stmt = stmt.order_by((cast(runs, Integer) * 1.0 / balls).asc())
    elif metric == "strike_rate":
        stmt = stmt.having(wkts > 0).order_by((cast(balls, Integer) * 1.0 / wkts).asc())
    elif metric == "average":
        stmt = stmt.having(wkts > 0).order_by((cast(runs, Integer) * 1.0 / wkts).asc())
    elif metric == "dots":
        stmt = stmt.order_by(func.coalesce(func.sum(case((and_(Delivery.is_legal.is_(True), Delivery.total_runs == 0), 1), else_=0)), 0).desc())
    else:
        raise ValueError(f"unknown phase bowling metric: {metric}")
    rows = db.execute(stmt.limit(limit)).all()
    names = _player_names(db, [r.player_id for r in rows])
    from app.statistics.engine import balls_to_overs
    out = []
    for rank, r in enumerate(rows, start=1):
        legal_b = int(r.balls)
        runs_val = int(r.runs_conceded)
        out.append({
            "rank": rank, "player_id": r.player_id, "player_name": names.get(r.player_id, "Unknown"),
            "phase": phase, "format": f.format, "balls": legal_b, "overs": balls_to_overs(legal_b),
            "runs_conceded": runs_val, "wickets": int(r.wickets),
            "economy": economy_rate(runs_val, legal_b),
            "average": bowling_average(runs_val, int(r.wickets)),
            "strike_rate": bowling_strike_rate(legal_b, int(r.wickets)),
            "dots": int(r.dots),
        })
    return out


# --------------------------------------------------------------------------
# Batter vs bowler matchups
# --------------------------------------------------------------------------
def matchup(db: Session, batter_id: int, bowler_id: int, format: str | None = None) -> dict[str, Any]:
    conds = [Delivery.batter_id == batter_id, Delivery.bowler_id == bowler_id]
    if format:
        conds.append(Match.match_type == format)
    balls = func.coalesce(func.sum(case((Delivery.is_wide.is_(False), 1), else_=0)), 0)
    runs = func.coalesce(func.sum(Delivery.batter_runs), 0)
    dismissals = func.coalesce(func.sum(case((Wicket.id.isnot(None), 1), else_=0)), 0)
    stmt = (
        select(
            func.count(Delivery.id).label("deliveries"), balls.label("balls"), runs.label("runs"),
            func.coalesce(func.sum(case((Delivery.batter_runs == 4, 1), else_=0)), 0).label("fours"),
            func.coalesce(func.sum(case((Delivery.batter_runs == 6, 1), else_=0)), 0).label("sixes"),
            dismissals.label("dismissals"),
            func.coalesce(func.sum(case((and_(Delivery.is_legal.is_(True), Delivery.total_runs == 0), 1), else_=0)), 0).label("dots"),
            func.count(func.distinct(Delivery.match_id)).label("matches"),
        )
        .select_from(Delivery)
        .join(Match, Match.id == Delivery.match_id)
        .outerjoin(Wicket, and_(Wicket.innings_id == Delivery.innings_id, Wicket.over_number == Delivery.over_number,
                                Wicket.ball_in_over == Delivery.ball_in_over, Wicket.batter_credited.is_(True),
                                Wicket.player_out_id == Delivery.batter_id, Wicket.bowler_id == Delivery.bowler_id))
        .where(*conds)
    )
    r = db.execute(stmt).first()
    names = _player_names(db, [batter_id, bowler_id])
    if r is None or not r.deliveries:
        return {"batter_id": batter_id, "batter_name": names.get(batter_id), "bowler_id": bowler_id,
                "bowler_name": names.get(bowler_id), "matches": 0, "deliveries": 0, "balls": 0, "runs": 0,
                "dismissals": 0, "fours": 0, "sixes": 0, "dots": 0, "strike_rate": None, "average": None,
                "sample_size": 0, "note": "No deliveries found for this pair in the selected scope."}
    b, runs_v, dis = int(r.balls), int(r.runs), int(r.dismissals)
    return {
        "batter_id": batter_id, "batter_name": names.get(batter_id), "bowler_id": bowler_id,
        "bowler_name": names.get(bowler_id), "matches": int(r.matches), "deliveries": int(r.deliveries),
        "balls": b, "runs": runs_v, "dismissals": dis, "fours": int(r.fours), "sixes": int(r.sixes),
        "dots": int(r.dots), "strike_rate": strike_rate(runs_v, b),
        "average": round(runs_v / dis, 2) if dis else None, "sample_size": b,
    }


# --------------------------------------------------------------------------
# Name resolution helpers
# --------------------------------------------------------------------------
def find_players_by_ids(db: Session, ids: list[int]) -> dict[int, Player]:
    if not ids:
        return {}
    return {p.id: p for p in db.query(Player).filter(Player.id.in_(ids))}
