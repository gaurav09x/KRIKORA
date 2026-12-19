"""Team profile, record and head-to-head services."""
from __future__ import annotations

from typing import Any

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import BattingInnings, BowlingInnings, Competition, Match, Team, Venue
from app.services.matches import list_matches


def _record_for_matches(rows: list[Match], team_id: int) -> dict[str, int]:
    played = won = lost = tied = no_result = draw = 0
    for m in rows:
        played += 1
        if m.outcome_result == "tie":
            tied += 1
        elif m.outcome_result == "no_result":
            no_result += 1
        elif m.outcome_result == "draw":
            draw += 1
        elif m.winner_team_id == team_id:
            won += 1
        elif m.winner_team_id is not None:
            lost += 1
    decided = won + lost
    return {
        "played": played, "won": won, "lost": lost, "tied": tied, "draw": draw, "no_result": no_result,
        "win_percentage": round(won * 100.0 / decided, 2) if decided else None,
    }


def _team_or_404(db: Session, team_id: int) -> Team:
    t = db.get(Team, team_id)
    if t is None:
        raise NotFoundError("team", team_id)
    return t


def list_teams(db: Session, q: str | None = None, page: int = 1, page_size: int = 30, team_type: str | None = None) -> dict[str, Any]:
    stmt = db.query(Team)
    if q:
        stmt = stmt.filter(Team.name.ilike(f"%{q.strip()}%"))
    if team_type:
        stmt = stmt.filter(Team.team_type == team_type)
    total = stmt.count()
    rows = stmt.order_by(Team.name.asc()).offset((page - 1) * page_size).limit(page_size).all()
    items = []
    if rows:
        ids = [t.id for t in rows]
        counts: dict[int, int] = {}
        for t1, t2, c in db.query(Match.team1_id, Match.team2_id, func.count(Match.id)).filter(
            or_(Match.team1_id.in_(ids), Match.team2_id.in_(ids))
        ).group_by(Match.team1_id, Match.team2_id).all():
            counts[t1] = counts.get(t1, 0) + c
            counts[t2] = counts.get(t2, 0) + c
        items = [{
            "id": t.id, "name": t.name, "team_type": t.team_type, "country": t.country,
            "matches": counts.get(t.id, 0),
        } for t in rows]
    return {"items": items, "page": page, "page_size": page_size, "total": total, "pages": (total + page_size - 1) // page_size}


def get_team(db: Session, team_id: int, format: str | None = None) -> dict[str, Any]:
    t = _team_or_404(db, team_id)
    conds = [or_(Match.team1_id == team_id, Match.team2_id == team_id)]
    if format:
        conds.append(Match.match_type == format)
    matches = db.query(Match).filter(*conds).order_by(Match.match_date.desc(), Match.id.desc()).all()
    overall = _record_for_matches(matches, team_id)
    by_format: dict[str, list[Match]] = {}
    for m in matches:
        by_format.setdefault(m.match_type, []).append(m)
    formats = [{"format": fmt, **{k: v for k, v in _record_for_matches(rows, team_id).items()},
                "first_match": min(r.match_date for r in rows).isoformat(),
                "last_match": max(r.match_date for r in rows).isoformat()} for fmt, rows in
               sorted(by_format.items(), key=lambda x: -len(x[1]))]
    # Head to head
    h2h_groups: dict[int, list[Match]] = {}
    for m in matches:
        opp = m.team2_id if m.team1_id == team_id else m.team1_id
        h2h_groups.setdefault(opp, []).append(m)
    opp_names = dict(db.query(Team.id, Team.name).filter(Team.id.in_(list(h2h_groups))).all()) if h2h_groups else {}
    h2h = sorted([
        {"opponent_id": oid, "opponent": opp_names.get(oid, "Unknown"), **_record_for_matches(rows, team_id)}
        for oid, rows in h2h_groups.items()
    ], key=lambda x: -x["played"])
    # Top contributors from stored innings
    bat = db.query(
        BattingInnings.player_id, func.coalesce(func.sum(BattingInnings.runs), 0).label("runs"),
        func.count(BattingInnings.id).label("innings"),
        func.coalesce(func.sum(BattingInnings.balls), 0).label("balls"),
    ).filter(BattingInnings.team_id == team_id)
    bowl = db.query(
        BowlingInnings.player_id, func.coalesce(func.sum(BowlingInnings.wickets), 0).label("wickets"),
        func.coalesce(func.sum(BowlingInnings.runs_conceded), 0).label("runs_conceded"),
        func.coalesce(func.sum(BowlingInnings.balls), 0).label("balls"),
        func.count(BowlingInnings.id).label("innings"),
    ).filter(BowlingInnings.team_id == team_id)
    if format:
        bat = bat.filter(BattingInnings.match_type == format)
        bowl = bowl.filter(BowlingInnings.match_type == format)
    bat_rows = bat.group_by(BattingInnings.player_id).order_by(func.sum(BattingInnings.runs).desc()).limit(5).all()
    bowl_rows = bowl.group_by(BowlingInnings.player_id).order_by(func.sum(BowlingInnings.wickets).desc()).limit(5).all()
    from app.models import Player
    pids = {r.player_id for r in bat_rows} | {r.player_id for r in bowl_rows}
    pnames = dict(db.query(Player.id, Player.name).filter(Player.id.in_(pids)).all()) if pids else {}
    recent = list_matches(db, team_id=team_id, format=format, page=1, page_size=5)
    # Competition history (stored matches only)
    comp_groups: dict[int, list[Match]] = {}
    for m in matches:
        if m.competition_id is not None:
            comp_groups.setdefault(m.competition_id, []).append(m)
    comp_names = dict(db.query(Competition.id, Competition.name).filter(Competition.id.in_(list(comp_groups))).all()) if comp_groups else {}
    competition_history = sorted([
        {"competition_id": cid, "competition": comp_names.get(cid, "Unknown"),
         "seasons": sorted({m.season for m in rows if m.season}),
         **{k: v for k, v in _record_for_matches(rows, team_id).items()}}
        for cid, rows in comp_groups.items()
    ], key=lambda x: -x["played"])
    return {
        "id": t.id, "name": t.name, "team_type": t.team_type, "country": t.country,
        "aliases": (t.identifier_sources or {}),
        "record": {"overall": overall, "by_format": formats},
        "head_to_head": h2h,
        "top_run_scorers": [
            {"player_id": r.player_id, "player": pnames.get(r.player_id), "runs": int(r.runs), "innings": int(r.innings),
             "strike_rate": round(int(r.runs) * 100.0 / int(r.balls), 2) if int(r.balls) else None}
            for r in bat_rows
        ],
        "top_wicket_takers": [
            {"player_id": r.player_id, "player": pnames.get(r.player_id), "wickets": int(r.wickets),
             "innings": int(r.innings), "economy": round(int(r.runs_conceded) / (int(r.balls) / 6), 2) if int(r.balls) else None}
            for r in bowl_rows
        ],
        "recent_matches": recent["items"],
        "competition_history": competition_history,
        "data_coverage": {
            "first_match": min((m.match_date for m in matches), default=None).isoformat() if matches else None,
            "last_match": max((m.match_date for m in matches), default=None).isoformat() if matches else None,
            "matches": len(matches),
            "note": "Record covers stored matches only. Home/away splits are not available because the source has no country metadata.",
        },
    }


def team_venue_record(db: Session, team_id: int, venue_id: int) -> dict[str, Any]:
    _team_or_404(db, team_id)
    venue = db.get(Venue, venue_id)
    if venue is None:
        raise NotFoundError("venue", venue_id)
    rows = db.query(Match).filter(
        or_(Match.team1_id == team_id, Match.team2_id == team_id), Match.venue_id == venue_id
    ).all()
    return {"team_id": team_id, "venue_id": venue_id, "venue": venue.name, "record": _record_for_matches(rows, team_id),
            "sample_size": len(rows)}
