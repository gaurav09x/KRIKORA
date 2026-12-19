"""Competition, season and standings services."""
from __future__ import annotations

from typing import Any

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.errors import BadRequestError, NotFoundError
from app.models import Competition, CompetitionSeason, DataSource, Innings, Match, Team
from app.services.stats_queries import StatsFilters, batting_leaders, bowling_leaders

LIMITED_OVERS = {"T20", "IT20", "ODI", "ODM"}


def list_competitions(db: Session, q: str | None = None, gender: str | None = None, page: int = 1, page_size: int = 30) -> dict[str, Any]:
    stmt = db.query(Competition)
    if q:
        stmt = stmt.filter(Competition.name.ilike(f"%{q.strip()}%"))
    if gender:
        stmt = stmt.filter(Competition.gender == gender)
    total = stmt.count()
    rows = stmt.order_by(Competition.name.asc()).offset((page - 1) * page_size).limit(page_size).all()
    ids = [c.id for c in rows]
    stats: dict[int, dict[str, Any]] = {}
    if ids:
        agg = db.query(
            Match.competition_id, func.count(Match.id), func.min(Match.match_date), func.max(Match.match_date),
            func.count(func.distinct(Match.season)),
        ).filter(Match.competition_id.in_(ids)).group_by(Match.competition_id).all()
        for cid, count, first, last, seasons in agg:
            stats[cid] = {"matches": count, "first_match": first.isoformat() if first else None,
                          "latest_match": last.isoformat() if last else None, "seasons": seasons}
    items = [{
        "id": c.id, "name": c.name, "competition_type": c.competition_type, "gender": c.gender,
        "match_types": c.match_types or [], **stats.get(c.id, {"matches": 0, "first_match": None, "latest_match": None, "seasons": 0}),
    } for c in rows]
    return {"items": items, "page": page, "page_size": page_size, "total": total, "pages": (total + page_size - 1) // page_size}


def get_competition(db: Session, competition_id: int) -> dict[str, Any]:
    c = db.get(Competition, competition_id)
    if c is None:
        raise NotFoundError("competition", competition_id)
    seasons = db.query(CompetitionSeason).filter(CompetitionSeason.competition_id == competition_id).order_by(CompetitionSeason.season.desc()).all()
    counts = dict(db.query(Match.season, func.count(Match.id)).filter(Match.competition_id == competition_id).group_by(Match.season).all())
    first, last = db.query(func.min(Match.match_date), func.max(Match.match_date)).filter(Match.competition_id == competition_id).first()
    return {
        "id": c.id, "name": c.name, "competition_type": c.competition_type, "gender": c.gender,
        "match_types": c.match_types or [],
        "first_match": first.isoformat() if first else None,
        "latest_match": last.isoformat() if last else None,
        "total_matches": sum(counts.values()),
        "seasons": [{
            "season": s.season, "matches": counts.get(s.season, s.matches_count or 0),
            "start_date": s.start_date.isoformat() if s.start_date else None,
            "end_date": s.end_date.isoformat() if s.end_date else None,
        } for s in seasons],
        "note": "Season lists come from stored matches only. Missing seasons mean no matches are stored for them, not that they were never played.",
    }


def standings(db: Session, competition_id: int, season: str) -> dict[str, Any]:
    comp = db.get(Competition, competition_id)
    if comp is None:
        raise NotFoundError("competition", competition_id)
    matches = db.query(Match).filter(Match.competition_id == competition_id, Match.season == season).all()
    if not matches:
        raise NotFoundError("season", f"{competition_id}:{season}")
    formats = sorted({m.match_type for m in matches})
    if any(f not in LIMITED_OVERS for f in formats):
        return {
            "competition": {"id": comp.id, "name": comp.name}, "season": season,
            "available": False, "formats": formats,
            "reason": "Points tables are only calculated for limited-overs competitions. Test and multi-day matches do not use league points.",
        }
    # Team names
    team_ids = {m.team1_id for m in matches} | {m.team2_id for m in matches}
    names = dict(db.query(Team.id, Team.name).filter(Team.id.in_(team_ids)).all())
    table: dict[int, dict[str, Any]] = {
        tid: {"team_id": tid, "team": names.get(tid, "Unknown"), "played": 0, "won": 0, "lost": 0, "tied": 0,
              "no_result": 0, "points": 0, "runs_for": 0, "balls_faced": 0, "runs_against": 0, "balls_bowled": 0}
        for tid in team_ids
    }
    match_ids = [m.id for m in matches]
    innings_rows = db.query(Innings).filter(Innings.match_id.in_(match_ids)).all()
    inn_by_match: dict[int, list[Innings]] = {}
    for inn in innings_rows:
        inn_by_match.setdefault(inn.match_id, []).append(inn)
    excluded_nrr = 0
    for m in matches:
        t1, t2 = table[m.team1_id], table[m.team2_id]
        t1["played"] += 1
        t2["played"] += 1
        if m.outcome_result == "no_result":
            t1["no_result"] += 1
            t2["no_result"] += 1
            t1["points"] += 1
            t2["points"] += 1
            continue
        if m.outcome_result == "tie":
            t1["tied"] += 1
            t2["tied"] += 1
            t1["points"] += 1
            t2["points"] += 1
        elif m.winner_team_id == m.team1_id:
            t1["won"] += 1
            t2["lost"] += 1
            t1["points"] += 2
        elif m.winner_team_id == m.team2_id:
            t2["won"] += 1
            t1["lost"] += 1
            t2["points"] += 2
        # NRR: only decided matches (not no-result, not tie). Abandoned/D/L matches are included as recorded.
        if m.outcome_result in ("no_result", "tie", "draw") or m.winner_team_id is None:
            excluded_nrr += 1
            if m.outcome_result not in ("no_result", "tie", "draw"):
                t1["played"] -= 0
            continue
        inns = sorted(inn_by_match.get(m.id, []), key=lambda i: i.innings_number)
        if len(inns) < 2:
            excluded_nrr += 1
            continue
        bpo = m.balls_per_over or 6
        quota_balls = (m.overs_limit or 0) * bpo
        for inn in inns:
            if inn.is_super_over:
                continue
            batting = table.get(inn.batting_team_id)
            bowling = table.get(inn.bowling_team_id)
            if batting is None or bowling is None:
                continue
            balls = inn.legal_balls
            if quota_balls and inn.total_wickets >= 10 and balls < quota_balls:
                balls = quota_balls  # all out: the full quota is used for NRR
            batting["runs_for"] += inn.total_runs
            batting["balls_faced"] += balls
            bowling["runs_against"] += inn.total_runs
            bowling["balls_bowled"] += balls
    rows = []
    for t in table.values():
        nrr = None
        if t["balls_faced"] > 0 and t["balls_bowled"] > 0:
            nrr = round((t["runs_for"] / (t["balls_faced"] / 6.0)) - (t["runs_against"] / (t["balls_bowled"] / 6.0)), 3)
        rows.append({
            "team_id": t["team_id"], "team": t["team"], "played": t["played"], "won": t["won"], "lost": t["lost"],
            "tied": t["tied"], "no_result": t["no_result"], "points": t["points"], "net_run_rate": nrr,
        })
    rows.sort(key=lambda r: (-r["points"], -(r["net_run_rate"] if r["net_run_rate"] is not None else -999)))
    for i, r in enumerate(rows, start=1):
        r["position"] = i
    return {
        "competition": {"id": comp.id, "name": comp.name}, "season": season, "available": True,
        "points_rule": "Win = 2, Tie or No result = 1, Loss = 0",
        "matches_counted": len(matches), "nrr_excluded_matches": excluded_nrr,
        "standings": rows,
        "notes": [
            "Calculated from stored match results only. Matches not yet imported are not counted.",
            "Net run rate excludes no-results and ties, and uses the full overs quota when a side is all out. Duckworth-Lewis revised targets are not adjusted for.",
        ],
    }


def competition_leaders(db: Session, competition_id: int, season: str | None, kind: str, metric: str,
                        limit: int = 20, min_balls: int | None = None) -> dict[str, Any]:
    comp = db.get(Competition, competition_id)
    if comp is None:
        raise NotFoundError("competition", competition_id)
    if kind not in ("batting", "bowling"):
        raise BadRequestError("kind must be 'batting' or 'bowling'")
    f = StatsFilters(competition_id=competition_id, season=season)
    if kind == "batting":
        rows = batting_leaders(db, f, metric, limit=limit, min_balls=min_balls)
    else:
        rows = bowling_leaders(db, f, metric, limit=limit, min_balls=min_balls)
    return {"competition": {"id": comp.id, "name": comp.name}, "season": season, "kind": kind,
            "metric": metric, "items": rows}
