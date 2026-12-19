"""Venue listing and profile service."""
from __future__ import annotations

from typing import Any

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import Innings, Match, Team, Venue


def list_venues(db: Session, q: str | None = None, page: int = 1, page_size: int = 30) -> dict[str, Any]:
    stmt = db.query(Venue)
    if q:
        stmt = stmt.filter(Venue.name.ilike(f"%{q.strip()}%"))
    total = stmt.count()
    rows = stmt.order_by(Venue.name.asc()).offset((page - 1) * page_size).limit(page_size).all()
    counts = dict(db.query(Match.venue_id, func.count(Match.id)).filter(Match.venue_id.in_([v.id for v in rows])).group_by(Match.venue_id).all()) if rows else {}
    return {"items": [{"id": v.id, "name": v.name, "city": v.city, "matches": counts.get(v.id, 0)} for v in rows],
            "page": page, "page_size": page_size, "total": total}


def get_venue(db: Session, venue_id: int) -> dict[str, Any]:
    v = db.get(Venue, venue_id)
    if v is None:
        raise NotFoundError("venue", venue_id)
    matches = db.query(Match).filter(Match.venue_id == venue_id).all()
    first_inn_scores = []
    if matches:
        rows = db.query(Innings.total_runs, Innings.total_wickets, Innings.legal_balls, Innings.is_super_over).join(
            Match, Match.id == Innings.match_id).filter(Match.venue_id == venue_id, Innings.innings_number == 1, Innings.is_super_over.is_(False)).all()
        first_inn_scores = [r[0] for r in rows if r[2] > 0]
    by_format: dict[str, int] = {}
    toss_bat = toss_field = 0
    bat_first_won = chase_won = tied = no_result = 0
    for m in matches:
        by_format[m.match_type] = by_format.get(m.match_type, 0) + 1
        if m.toss_decision == "bat":
            toss_bat += 1
        elif m.toss_decision == "field":
            toss_field += 1
    # Bat-first vs chase results at this venue (innings 1 side vs innings 2 side)
    if matches:
        first_teams = dict(db.query(Innings.match_id, Innings.batting_team_id).filter(
            Innings.match_id.in_([m.id for m in matches]), Innings.innings_number == 1,
            Innings.is_super_over.is_(False)).all())
        for m in matches:
            if m.outcome_result == "no_result":
                no_result += 1
            elif m.outcome_result == "tie":
                tied += 1
            elif m.winner_team_id is None:
                continue
            elif first_teams.get(m.id) == m.winner_team_id:
                bat_first_won += 1
            else:
                chase_won += 1
    highest_totals = []
    if matches:
        top_rows = db.query(Innings, Team.name)
        top_rows = top_rows.join(Match, Match.id == Innings.match_id).join(
            Team, Team.id == Innings.batting_team_id).filter(
            Match.venue_id == venue_id, Innings.is_super_over.is_(False)).order_by(
            Innings.total_runs.desc(), Innings.legal_balls.asc()).limit(5).all()
        from app.statistics.engine import balls_to_overs
        highest_totals = [{
            "team": tname, "runs": inn.total_runs, "wickets": inn.total_wickets,
            "overs": balls_to_overs(inn.legal_balls), "match_id": inn.match_id,
        } for inn, tname in top_rows]
    return {
        "id": v.id, "name": v.name, "city": v.city, "country": v.country,
        "matches": len(matches),
        "first_match": min((m.match_date for m in matches), default=None).isoformat() if matches else None,
        "latest_match": max((m.match_date for m in matches), default=None).isoformat() if matches else None,
        "by_format": by_format,
        "average_first_innings_score": round(sum(first_inn_scores) / len(first_inn_scores), 2) if first_inn_scores else None,
        "first_innings_sample": len(first_inn_scores),
        "toss": {"chose_bat": toss_bat, "chose_field": toss_field},
        "results": {"bat_first_won": bat_first_won, "chasing_won": chase_won, "tied": tied,
                     "no_result": no_result, "decided": bat_first_won + chase_won},
        "highest_totals": highest_totals,
        "note": "Venue statistics cover stored matches only. Country metadata is not provided by the source.",
    }
