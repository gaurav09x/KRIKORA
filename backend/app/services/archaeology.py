"""Ball-by-Ball Archaeology: delivery-level match exploration.

Coverage rule: delivery controls are only offered when stored deliveries
exist. Scorecard-only matches return `available: false` with the reason, and
never get synthetic deliveries.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import Delivery, Innings, Match, Wicket
from app.services.insight_core import coverage_block, player_names
from app.statistics.engine import balls_to_overs


def _innings_or_404(db: Session, innings_id: int) -> Innings:
    inn = db.get(Innings, innings_id)
    if inn is None:
        raise NotFoundError("innings", innings_id)
    return inn


def deliveries(db: Session, innings_id: int, over_from: int | None = None, over_to: int | None = None,
               page: int = 1, page_size: int = 60) -> dict[str, Any]:
    inn = _innings_or_404(db, innings_id)
    match = db.get(Match, inn.match_id)
    total = db.query(func.count(Delivery.id)).filter(Delivery.innings_id == innings_id).scalar() or 0
    if not total:
        return {
            "available": False,
            "innings_id": innings_id,
            "match_id": inn.match_id,
            "innings_number": inn.innings_number,
            "reason": (
                "This match has a scorecard but no stored ball-by-ball data, so delivery-level "
                "exploration is not possible. KRIKORA does not create synthetic deliveries."
            ),
            "scorecard": {
                "total_runs": inn.total_runs, "total_wickets": inn.total_wickets,
                "legal_balls": inn.legal_balls, "overs": balls_to_overs(inn.legal_balls),
            },
            "coverage": coverage_block(db, sample_size=0, has_ball_by_ball=False),
        }
    q = db.query(Delivery).filter(Delivery.innings_id == innings_id)
    if over_from is not None:
        q = q.filter(Delivery.over_number >= over_from)
    if over_to is not None:
        q = q.filter(Delivery.over_number <= over_to)
    rows = q.order_by(Delivery.over_number, Delivery.ball_in_over).offset((page - 1) * page_size).limit(page_size).all()
    ids = {d.batter_id for d in rows} | {d.bowler_id for d in rows} | {d.non_striker_id for d in rows}
    names = player_names(db, ids)
    wicket_rows = (
        db.query(Wicket).filter(Wicket.innings_id == innings_id).all()
    )
    wicket_map = {(w.over_number, w.ball_in_over): w for w in wicket_rows}
    out = []
    running = 0
    for d in rows:
        running += d.total_runs
        w = wicket_map.get((d.over_number, d.ball_in_over))
        out.append({
            "over": d.over_number + 1, "over_index": d.over_number, "ball": d.ball_in_over,
            "batter": names.get(d.batter_id), "bowler": names.get(d.bowler_id),
            "runs_off_bat": d.batter_runs, "extras": d.extras or {}, "total_runs": d.total_runs,
            "is_legal": d.is_legal, "wicket": ({"kind": w.kind, "player_out": names.get(w.player_out_id)} if w else None),
        })
    return {
        "available": True,
        "innings_id": innings_id, "match_id": inn.match_id, "innings_number": inn.innings_number,
        "total_deliveries": int(total), "page": page, "page_size": page_size,
        "overs_shown": sorted({d["over"] for d in out}),
        "deliveries": out,
        "scorecard": {"total_runs": inn.total_runs, "total_wickets": inn.total_wickets,
                      "overs": balls_to_overs(inn.legal_balls)},
        "coverage": coverage_block(db, sample_size=int(total), has_ball_by_ball=True),
    }


def turning_points(db: Session, innings_id: int) -> dict[str, Any]:
    """Statistical turning-point candidates computed from deliveries.

    These are descriptions of scoring changes, not explanations of the result.
    """
    inn = _innings_or_404(db, innings_id)
    rows = (
        db.query(Delivery.over_number, Delivery.ball_in_over, Delivery.total_runs, Delivery.batter_runs,
                 Delivery.is_legal)
        .filter(Delivery.innings_id == innings_id)
        .order_by(Delivery.over_number, Delivery.ball_in_over).all()
    )
    if not rows:
        return {
            "available": False, "innings_id": innings_id,
            "reason": "No stored deliveries for this innings. Turning points need ball-by-ball data.",
            "coverage": coverage_block(db, sample_size=0, has_ball_by_ball=False),
        }
    wickets = (
        db.query(Wicket.over_number, Wicket.ball_in_over, Wicket.kind, Wicket.player_out_id)
        .filter(Wicket.innings_id == innings_id).all()
    )
    wk_map = {(int(w[0]), int(w[1])): w for w in wickets}
    names = player_names(db, [int(w[3]) for w in wickets])

    # Runs and wickets per over.
    per_over: dict[int, dict[str, int]] = {}
    for over, ball, total, _batter_runs, _legal in rows:
        slot = per_over.setdefault(int(over), {"runs": 0, "wickets": 0, "balls": 0})
        slot["runs"] += int(total or 0)
        if (int(over), int(ball)) in wk_map:
            slot["wickets"] += 1
        if _legal:
            slot["balls"] += 1

    points: list[dict[str, Any]] = []
    overs_sorted = sorted(per_over)
    runs_list = [per_over[o]["runs"] for o in overs_sorted]
    mean = sum(runs_list) / len(runs_list) if runs_list else 0

    # Expensive overs: at least 18 runs and 2x the innings mean.
    for o in overs_sorted:
        v = per_over[o]["runs"]
        if v >= 18 and v >= mean * 2:
            points.append({
                "type": "expensive_over", "over": o + 1, "runs": v,
                "detail": f"{v} runs conceded in over {o + 1}, at least twice the innings average of {mean:.1f} per over.",
            })
    # Wicket clusters: two or more wickets in one over.
    for o in overs_sorted:
        w = per_over[o]["wickets"]
        if w >= 2:
            detail_wkts = [wk_map[k] for k in wk_map if k[0] == o]
            points.append({
                "type": "wicket_cluster", "over": o + 1, "wickets": w,
                "detail": f"{w} wickets in over {o + 1}: " + ", ".join(
                    f"{names.get(int(x[3]), 'Unknown')} ({x[2]})" for x in detail_wkts),
            })
    # Run-rate acceleration: an over at least 2.5x the previous over, both meaningful.
    for i in range(1, len(overs_sorted)):
        prev, cur = per_over[overs_sorted[i - 1]]["runs"], per_over[overs_sorted[i]]["runs"]
        if prev >= 4 and cur >= prev * 2.5 and cur >= 12:
            points.append({
                "type": "acceleration", "over": overs_sorted[i] + 1,
                "runs": cur, "previous_over_runs": prev,
                "detail": f"Scoring rose from {prev} to {cur} runs in over {overs_sorted[i] + 1}.",
            })
    return {
        "available": True, "innings_id": innings_id,
        "turning_points": points[:20],
        "count": len(points),
        "method": (
            "Deterministic rules on stored deliveries: an over with 18+ runs at 2x the innings "
            "average is 'expensive'; two wickets in an over is a 'cluster'; an over at 2.5x the "
            "previous over (12+ runs) is an 'acceleration'. These are statistical candidates, "
            "not proof of why the match was won."
        ),
        "coverage": coverage_block(db, sample_size=len(rows), has_ball_by_ball=True),
    }


def search_innings(db: Session, q: str, limit: int = 12) -> dict[str, Any]:
    """Find stored innings by player or team name (so a user never types an innings ID)."""
    text = (q or "").strip()
    if len(text) < 2:
        return {"query": q, "innings": [], "note": "Type at least 2 letters of a player or team name."}
    from sqlalchemy import or_
    from app.models import BattingInnings, Player, Team
    like = f"%{text}%"
    team_ids = [tid for (tid,) in db.query(Team.id).filter(Team.name.ilike(like)).limit(10).all()]
    player_ids = [
        pid for (pid,) in db.query(Player.id)
        .filter(Player.name.ilike(like) | func.coalesce(Player.full_name, "").ilike(like))
        .limit(10).all()
    ]
    conds = []
    if team_ids:
        conds.append(Innings.batting_team_id.in_(team_ids))
        conds.append(Innings.bowling_team_id.in_(team_ids))
    if player_ids:
        sub = db.query(BattingInnings.innings_id).filter(BattingInnings.player_id.in_(player_ids))
        conds.append(Innings.id.in_(sub))
    if not conds:
        return {"query": q, "innings": [], "note": "No stored player or team name matches this search."}
    rows = (
        db.query(Innings, Match)
        .join(Match, Match.id == Innings.match_id)
        .filter(or_(*conds), Innings.is_super_over.is_(False))
        .order_by(Match.match_date.desc(), Innings.id.desc())
        .limit(limit).all()
    )
    tnames = dict(db.query(Team.id, Team.name).all())
    out = []
    for inn, m in rows:
        out.append({
            "innings_id": inn.id, "match_id": m.id,
            "match_date": m.match_date.isoformat() if m.match_date else None,
            "match_type": m.match_type,
            "match_label": f"{tnames.get(m.team1_id, 'Team 1')} vs {tnames.get(m.team2_id, 'Team 2')}",
            "batting_team": tnames.get(inn.batting_team_id, "Unknown team"),
            "innings_number": inn.innings_number,
            "score_text": f"{inn.total_runs}/{inn.total_wickets} in {balls_to_overs(inn.legal_balls)} overs",
            "has_ball_by_ball": bool(getattr(m, "has_ball_by_ball", False)),
        })
    return {
        "query": q, "innings": out,
        "matched_players": len(player_ids), "matched_teams": len(team_ids),
        "note": "Innings are matched by stored player or team name and listed newest first. Pick one to open its deliveries.",
    }
