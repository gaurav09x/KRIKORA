"""Rivalry Universe: verified head-to-head records between teams and players."""
from __future__ import annotations

from typing import Any

from sqlalchemy import Integer, and_, case, func, or_
from sqlalchemy.orm import Session

from app.core.errors import BadRequestError, NotFoundError
from app.models import (
    Delivery,
    Innings,
    Match,
    Team,
    Wicket,
)
from app.services.insight_core import (
    MIN_MATCHES_FOR_H2H,
    coverage_block,
    player_names,
)

RECORD_TYPES = {"win", "tie", "draw", "no result"}


def _team_or_404(db: Session, team_id: int) -> Team:
    t = db.get(Team, team_id)
    if t is None:
        raise NotFoundError("team", team_id)
    return t


def _pair_condition(a: int, b: int):
    return or_(
        and_(Match.team1_id == a, Match.team2_id == b),
        and_(Match.team1_id == b, Match.team2_id == a),
    )


def head_to_head(db: Session, team_a: int, team_b: int) -> dict[str, Any]:
    if team_a == team_b:
        raise BadRequestError("Pick two different teams")
    a, b = _team_or_404(db, team_a), _team_or_404(db, team_b)
    matches = (
        db.query(Match)
        .filter(_pair_condition(team_a, team_b))
        .order_by(Match.match_date.asc(), Match.id.asc())
        .all()
    )
    if not matches:
        return {
            "team_a": {"id": a.id, "name": a.name, "country": a.country},
            "team_b": {"id": b.id, "name": b.name, "country": b.country},
            "total_matches": 0,
            "note": "No stored matches between these teams in the official dataset.",
            "record_type": "OFFICIAL",
            "coverage": coverage_block(db, sample_size=0),
        }
    by_format: dict[str, dict[str, Any]] = {}
    by_venue: dict[int, dict[str, Any]] = {}
    timeline = []
    for m in matches:
        fmt = by_format.setdefault(m.match_type, {"format": m.match_type, "matches": 0, "a_wins": 0, "b_wins": 0,
                                                  "ties": 0, "draws": 0, "no_results": 0})
        fmt["matches"] += 1
        result = (m.outcome_result or "").lower()
        if m.winner_team_id == team_a:
            fmt["a_wins"] += 1
        elif m.winner_team_id == team_b:
            fmt["b_wins"] += 1
        elif result == "tie":
            fmt["ties"] += 1
        elif result == "draw":
            fmt["draws"] += 1
        else:
            fmt["no_results"] += 1
        if m.venue_id is not None:
            v = by_venue.setdefault(m.venue_id, {"venue_id": m.venue_id, "matches": 0, "a_wins": 0, "b_wins": 0})
            v["matches"] += 1
            if m.winner_team_id == team_a:
                v["a_wins"] += 1
            elif m.winner_team_id == team_b:
                v["b_wins"] += 1
        timeline.append({
            "match_id": m.id, "date": m.match_date.isoformat() if m.match_date else None,
            "format": m.match_type, "season": m.season, "venue_id": m.venue_id,
            "winner_team_id": m.winner_team_id, "outcome_text": m.outcome_text,
            "outcome_by_runs": m.outcome_by_runs, "outcome_by_wickets": m.outcome_by_wickets,
            "competition_id": m.competition_id,
        })

    # Aggregate team totals for the pair in one query.
    rows = (
        db.query(
            Match.id,
            Innings.batting_team_id,
            func.coalesce(func.sum(Innings.total_runs), 0),
            func.coalesce(func.sum(Innings.total_wickets), 0),
            func.coalesce(func.sum(Innings.legal_balls), 0),
        )
        .join(Innings, Innings.match_id == Match.id)
        .filter(_pair_condition(team_a, team_b))
        .group_by(Match.id, Innings.batting_team_id)
        .all()
    )
    totals: dict[int, list[tuple[int, int, int]]] = {team_a: [], team_b: []}
    for _mid, batting_team, runs, wkts, balls in rows:
        if batting_team in totals:
            totals[batting_team].append((int(runs), int(wkts), int(balls)))

    def _team_totals(team: int) -> dict[str, Any] | None:
        items = totals.get(team) or []
        if not items:
            return None
        high = max(items, key=lambda x: (x[0], -x[1]))
        low = min(items, key=lambda x: (x[0], -x[2]))
        runs = sum(x[0] for x in items)
        balls = sum(x[2] for x in items)
        return {
            "innings": len(items), "runs": runs, "highest": high[0], "lowest": low[0],
            "average_runs": round(runs / len(items), 2),
            "run_rate": round(runs * 6.0 / balls, 2) if balls else None,
        }

    leaders = _player_pair_totals(db, team_a, team_b)
    from app.services.insight_core import venue_names as _venue_names
    _vn = _venue_names(db)
    for _row in by_venue.values():
        _row["venue_name"] = _vn.get(_row["venue_id"]) or "Unknown venue"

    return {
        "team_a": {"id": a.id, "name": a.name, "country": a.country},
        "team_b": {"id": b.id, "name": b.name, "country": b.country},
        "total_matches": len(matches),
        "record_type": "OFFICIAL",
        "by_format": sorted(by_format.values(), key=lambda x: -x["matches"]),
        "by_venue": list(by_venue.values()),
        "timeline": timeline,
        "team_totals": {"a": _team_totals(team_a), "b": _team_totals(team_b)},
        "leaders": leaders,
        "note": (
            "Win, draw and no-result counts come from stored match results. \"No results\" "
            "includes abandoned and tied-decider matches with no winner stored."
        ),
        "coverage": coverage_block(db, sample_size=len(matches)),
    }


def _player_pair_totals(db: Session, team_a: int, team_b: int) -> dict[str, Any]:
    from app.services.stats_queries import (
        StatsFilters,
        batting_leaders,
        bowling_leaders,
    )

    out: dict[str, list[dict[str, Any]]] = {"a_batting": [], "b_batting": [], "a_bowling": [], "b_bowling": []}
    for key, f in [
        ("a_batting", StatsFilters(team_id=team_a, opponent_id=team_b)),
        ("b_batting", StatsFilters(team_id=team_b, opponent_id=team_a)),
        ("a_bowling", StatsFilters(team_id=team_a, opponent_id=team_b)),
        ("b_bowling", StatsFilters(team_id=team_b, opponent_id=team_a)),
    ]:
        if key.endswith("batting"):
            out[key] = batting_leaders(db, f, "runs", limit=5)
        else:
            out[key] = bowling_leaders(db, f, "wickets", limit=5)
    return out


# --------------------------------------------------------------------------
# Player rivalries (batter vs bowler)
# --------------------------------------------------------------------------
def player_rivalry(db: Session, batter_id: int, bowler_id: int, fmt: str | None = None) -> dict[str, Any]:
    if batter_id == bowler_id:
        raise BadRequestError("A player cannot face himself")
    names = player_names(db, [batter_id, bowler_id])
    if not names:
        raise NotFoundError("player", player_id)
    conds = [Delivery.batter_id == batter_id, Delivery.bowler_id == bowler_id]
    if fmt:
        conds.append(Match.match_type == fmt)
    rows = (
        db.query(
            Match.match_type,
            func.count(Delivery.id),
            func.coalesce(func.sum(func.cast(Delivery.is_wide.is_(False), Integer)), 0),
            func.coalesce(func.sum(Delivery.batter_runs), 0),
            func.coalesce(func.sum(case((Delivery.batter_runs == 4, 1), else_=0)), 0),
            func.coalesce(func.sum(case((Delivery.batter_runs == 6, 1), else_=0)), 0),
            func.count(func.distinct(Delivery.match_id)),
        )
        .join(Match, Match.id == Delivery.match_id)
        .filter(*conds)
        .group_by(Match.match_type)
        .all()
    )
    wicket_rows = (
        db.query(
            Match.match_type,
            func.count(Wicket.id),
        )
        .join(Match, Match.id == Wicket.match_id)
        .filter(
            Wicket.player_out_id == batter_id,
            Wicket.bowler_id == bowler_id,
            Wicket.batter_credited.is_(True),
            *( [Match.match_type == fmt] if fmt else [] ),
        )
        .group_by(Match.match_type)
        .all()
    )
    wk = {str(r[0]): int(r[1]) for r in wicket_rows}
    total_balls = 0
    total_runs = 0
    total_wk = 0
    series = []
    for fmt_name, deliveries, balls, runs, fours, sixes, matches in rows:
        b, r = int(balls or 0), int(runs or 0)
        w = wk.get(str(fmt_name), 0)
        total_balls += b
        total_runs += r
        total_wk += w
        series.append({
            "format": fmt_name, "matches": int(matches), "deliveries": int(deliveries),
            "balls": b, "runs": r, "dismissals": w, "fours": int(fours or 0), "sixes": int(sixes or 0),
            "strike_rate": round(r * 100.0 / b, 2) if b else None,
            "average": round(r / w, 2) if w else None,
        })
    series.sort(key=lambda x: -x["balls"])
    sufficient = total_balls >= 30
    return {
        "record_type": "OFFICIAL",
        "batter": {"id": batter_id, "name": names.get(batter_id)},
        "bowler": {"id": bowler_id, "name": names.get(bowler_id)},
        "format_filter": fmt,
        "totals": {
            "balls": total_balls, "runs": total_runs, "dismissals": total_wk,
            "strike_rate": round(total_runs * 100.0 / total_balls, 2) if total_balls else None,
            "average": round(total_runs / total_wk, 2) if total_wk else None,
            "dot_percentage": None,
        },
        "by_format": series,
        "sufficient_sample": sufficient,
        "note": (
            "Direct matchups need ball-by-ball data, which is available from 2002. "
            "Dismissals count only wickets credited to the bowler."
            + ("" if sufficient else " Fewer than 30 balls faced: read the numbers as a small sample.")
        ),
        "coverage": coverage_block(db, sample_size=total_balls, has_ball_by_ball=True),
    }


# --------------------------------------------------------------------------
# Rivalry list: existing pairings ranked by matches played
# --------------------------------------------------------------------------
def top_rivalries(db: Session, fmt: str | None = None, limit: int = 20) -> dict[str, Any]:
    a = Match.team1_id
    b = Match.team2_id
    lo = case((a < b, a), else_=b)
    hi = case((a < b, b), else_=a)
    conds = [Match.winner_team_id.isnot(None)]
    if fmt:
        conds.append(Match.match_type == fmt)
    rows = (
        db.query(lo.label("team_lo"), hi.label("team_hi"), func.count(Match.id).label("matches"))
        .filter(*conds)
        .group_by(lo, hi)
        .having(func.count(Match.id) >= MIN_MATCHES_FOR_H2H)
        .order_by(func.count(Match.id).desc())
        .limit(limit)
        .all()
    )
    from app.services.insight_core import team_names
    names = team_names(db)
    return {
        "record_type": "OFFICIAL",
        "rivalries": [
            {"team_a": {"id": r.team_lo, "name": names.get(r.team_lo)},
             "team_b": {"id": r.team_hi, "name": names.get(r.team_hi)},
             "matches": int(r.matches)}
            for r in rows
        ],
        "minimum_matches": MIN_MATCHES_FOR_H2H,
        "coverage": coverage_block(db),
    }
