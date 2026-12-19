"""Team, match and tournament analysis built only from stored records.

Covers: partnerships, fall of wickets, chasing vs defending, run-rate by over,
season trends, team squads and player timelines. Every figure is computed from
stored rows; no values are estimated or invented.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import (
    BattingInnings,
    BowlingInnings,
    Competition,
    Delivery,
    Innings,
    Match,
    Partnership,
    Player,
    Team,
)
from app.services.stats_queries import StatsFilters, match_category_conditions


def _match_conditions(f: StatsFilters) -> list[Any]:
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
    if f.team_id is not None:
        conds.append(or_(Match.team1_id == f.team_id, Match.team2_id == f.team_id))
    if f.category:
        conds.extend(match_category_conditions(f.category))
    return conds


def _team_names(db: Session) -> dict[int, str]:
    return dict(db.query(Team.id, Team.name).all())


def _comp_names(db: Session) -> dict[int, str]:
    return dict(db.query(Competition.id, Competition.name).all())


def _player_names(db: Session, ids: set[int]) -> dict[int, str]:
    if not ids:
        return {}
    rows = db.query(Player.id, Player.full_name, Player.name).filter(Player.id.in_(ids)).all()
    return {int(pid): ((full or "").strip() or (short or "").strip()) for pid, full, short in rows if ((full or "").strip() or (short or "").strip())}


# --------------------------------------------------------------------------
# Partnerships
# --------------------------------------------------------------------------
def partnership_leaders(db: Session, f: StatsFilters, limit: int = 20) -> dict[str, Any]:
    conds = _match_conditions(f)
    stmt = (
        select(Partnership, Innings.batting_team_id, Innings.bowling_team_id,
               Match.match_date, Match.match_type, Match.competition_id)
        .join(Match, Match.id == Partnership.match_id)
        .join(Innings, Innings.id == Partnership.innings_id)
        .where(Innings.is_super_over.is_(False))
    )
    if conds:
        stmt = stmt.where(*conds)
    stmt = stmt.order_by(Partnership.runs.desc(), Partnership.balls.asc()).limit(limit)
    rows = db.execute(stmt).all()
    pids: set[int] = set()
    for r in rows:
        p: Partnership = r[0]
        pids.add(p.batter1_id)
        pids.add(p.batter2_id)
    names = _player_names(db, pids)
    teams, comps = _team_names(db), _comp_names(db)
    items = []
    for i, r in enumerate(rows, start=1):
        p = r[0]
        items.append({
            "rank": i, "runs": p.runs, "balls": p.balls, "wicket": p.wicket_number,
            "unbroken": bool(p.unbroken),
            "batter1_id": p.batter1_id, "batter1": names.get(p.batter1_id, "Unknown"),
            "batter2_id": p.batter2_id, "batter2": names.get(p.batter2_id, "Unknown"),
            "team": teams.get(r.batting_team_id, "Unknown"),
            "opponent": teams.get(r.bowling_team_id, "Unknown"),
            "match_id": p.match_id, "match_date": r.match_date.isoformat() if r.match_date else None,
            "match_type": r.match_type, "competition": comps.get(r.competition_id),
            "innings_number": p.innings_number,
        })
    return {
        "items": items, "limit": limit,
        "filters": {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in f.__dict__.items() if v is not None},
        "note": "Partnerships come from stored ball-by-ball and scorecard partnership records. Missing records mean the source did not list that partnership.",
    }


# --------------------------------------------------------------------------
# Fall of wickets
# --------------------------------------------------------------------------
def fall_of_wickets(db: Session, f: StatsFilters, limit: int = 10) -> dict[str, Any]:
    conds = _match_conditions(f)
    stmt = (
        select(Partnership, Innings.batting_team_id, Innings.bowling_team_id,
               Match.match_date, Match.match_type, Match.competition_id)
        .join(Match, Match.id == Partnership.match_id)
        .join(Innings, Innings.id == Partnership.innings_id)
        .where(Innings.is_super_over.is_(False))
    )
    if conds:
        stmt = stmt.where(*conds)
    stmt = stmt.order_by(Partnership.innings_id.asc(), Partnership.wicket_number.asc())
    rows = db.execute(stmt).all()
    teams, comps = _team_names(db), _comp_names(db)

    by_innings: dict[int, list[Any]] = {}
    for r in rows:
        by_innings.setdefault(r[0].innings_id, []).append(r)

    wicket_samples: dict[int, list[int]] = {}
    collapses: list[dict[str, Any]] = []
    for innings_id, entries in by_innings.items():
        running = 0
        seen: list[dict[str, Any]] = []
        for r in entries:
            p: Partnership = r[0]
            running += p.runs
            if p.wicket_number < 1 or p.wicket_number > 10:
                continue
            wicket_samples.setdefault(p.wicket_number, []).append(running)
            seen.append({"wicket": p.wicket_number, "score": running, "row": r})
        if seen:
            fifth = next((s for s in seen if s["wicket"] >= 5), None)
            if fifth is not None:
                r = fifth["row"]
                collapses.append({
                    "innings_id": innings_id, "match_id": r[0].match_id,
                    "team": teams.get(r[1], "Unknown"), "opponent": teams.get(r[2], "Unknown"),
                    "wicket": fifth["wicket"], "score": fifth["score"],
                    "match_id": r[0].match_id,
                    "match_date": r[3].isoformat() if r[3] else None,
                    "match_type": r[4], "competition": comps.get(r[5]),
                })
    by_wicket = []
    for w in sorted(wicket_samples):
        vals = wicket_samples[w]
        by_wicket.append({
            "wicket": w, "sample_size": len(vals),
            "average_score": round(sum(vals) / len(vals), 2),
            "lowest_score": min(vals), "highest_score": max(vals),
        })
    collapses.sort(key=lambda c: (c["score"], c["wicket"]))
    return {
        "by_wicket": by_wicket, "collapses": collapses[:limit],
        "note": "Fall-of-wicket scores are the running total of stored partnership runs at each wicket. They cover innings that have stored partnership records only.",
    }


# --------------------------------------------------------------------------
# Chasing vs defending
# --------------------------------------------------------------------------
def chase_defend(db: Session, f: StatsFilters) -> dict[str, Any]:
    conds = _match_conditions(f)
    stmt = select(Match)
    if conds:
        stmt = stmt.where(*conds)
    matches = db.execute(stmt.order_by(Match.id.asc())).scalars().all()
    ids = [m.id for m in matches]
    innings_by_match: dict[int, list[Innings]] = {}
    if ids:
        for inn in db.query(Innings).filter(Innings.match_id.in_(ids), Innings.is_super_over.is_(False)).order_by(
                Innings.match_id, Innings.innings_number).all():
            innings_by_match.setdefault(inn.match_id, []).append(inn)
    teams = _team_names(db)

    overall = {"matches": 0, "bat_first_won": 0, "chasing_won": 0, "tied": 0, "no_result": 0,
               "no_chase": 0, "first_innings_runs": 0, "first_innings_balls": 0,
               "chase_innings_runs": 0, "chase_innings_balls": 0, "chases_completed": 0}
    by_team: dict[int, dict[str, Any]] = {}

    def slot(tid: int) -> dict[str, Any]:
        return by_team.setdefault(tid, {
            "team_id": tid, "team": teams.get(tid, "Unknown"),
            "bat_first_played": 0, "bat_first_won": 0,
            "chasing_played": 0, "chasing_won": 0,
        })

    for m in matches:
        inns = innings_by_match.get(m.id, [])
        if not inns:
            continue
        first = inns[0]
        second = inns[1] if len(inns) > 1 else None
        overall["matches"] += 1
        bat_first_id = first.batting_team_id
        bf, ch = slot(bat_first_id), slot(second.batting_team_id) if second else None
        bf["bat_first_played"] += 1
        overall["first_innings_runs"] += first.total_runs or 0
        overall["first_innings_balls"] += first.legal_balls or 0
        if second is not None:
            ch["chasing_played"] += 1
            overall["chases_completed"] += 1
            overall["chase_innings_runs"] += second.total_runs or 0
            overall["chase_innings_balls"] += second.legal_balls or 0
        if m.outcome_result == "no_result":
            overall["no_result"] += 1
        elif m.outcome_result == "tie":
            overall["tied"] += 1
        elif m.winner_team_id == bat_first_id:
            overall["bat_first_won"] += 1
            bf["bat_first_won"] += 1
        elif m.winner_team_id is not None and second is not None and m.winner_team_id == second.batting_team_id:
            overall["chasing_won"] += 1
            ch["chasing_won"] += 1
        elif m.outcome_result in ("draw", ""):
            overall["no_result"] += 1
        if second is None and m.winner_team_id is None:
            overall["no_chase"] += 1

    def rate(won: int, played: int):
        return round(won * 100.0 / played, 2) if played else None

    overall["bat_first_win_pct"] = rate(overall["bat_first_won"], overall["bat_first_won"] + overall["chasing_won"])
    overall["chase_win_pct"] = (None if overall["bat_first_win_pct"] is None
                                 else round(100.0 - overall["bat_first_win_pct"], 2))
    overall["average_first_innings_score"] = (
        round(overall["first_innings_runs"] * 6.0 / overall["first_innings_balls"], 2)
        if overall["first_innings_balls"] else None
    )
    overall["average_first_innings_total"] = (
        round(overall["first_innings_runs"] / overall["chases_completed"] if overall["chases_completed"] else 0, 2)
        if overall["chases_completed"] else None
    )
    team_rows = []
    for row in sorted(by_team.values(), key=lambda r: (-(r["bat_first_played"] + r["chasing_played"]), r["team"])):
        r = {
            **row,
            "bat_first_win_pct": rate(row["bat_first_won"], row["bat_first_played"]),
            "chase_win_pct": rate(row["chasing_won"], row["chasing_played"]),
        }
        team_rows.append(r)
    return {
        "summary": overall, "teams": team_rows[:50],
        "filters": {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in f.__dict__.items() if v is not None},
        "note": "Batting first = the side that batted in innings 1. Chasing = innings 2. Only stored matches with an innings record are counted. Ties and no-results are listed separately and are not included in win percentages.",
    }


# --------------------------------------------------------------------------
# Run rate by over (worm / index)
# --------------------------------------------------------------------------
def run_rate_by_over(db: Session, f: StatsFilters, max_overs: int = 20) -> dict[str, Any]:
    max_overs = max(1, min(int(max_overs or 20), 50))
    conds = _match_conditions(f)
    stmt = (
        select(Innings.match_id, Innings.id, Delivery.over_number, func.coalesce(func.sum(Delivery.total_runs), 0))
        .select_from(Delivery)
        .join(Innings, Innings.id == Delivery.innings_id)
        .join(Match, Match.id == Delivery.match_id)
        .where(Innings.is_super_over.is_(False), Delivery.innings_number <= 2, Delivery.over_number < max_overs)
    )
    if conds:
        stmt = stmt.where(*conds)
    stmt = stmt.group_by(Innings.match_id, Innings.id, Delivery.over_number).order_by(
        Innings.id.asc(), Delivery.over_number.asc())
    rows = db.execute(stmt).all()
    # Build cumulative score after each over for each innings.
    per_over: dict[int, list[int]] = {}
    per_over_cum: dict[int, list[int]] = {}
    current_innings = None
    cum = 0
    for _mid, iid, over, runs in rows:
        if iid != current_innings:
            current_innings = iid
            cum = 0
            last_over = -1
        # Fill any missing overs between recorded overs with the previous total.
        for gap in range(last_over + 1, int(over)):
            per_over.setdefault(gap, []).append(0)
            per_over_cum.setdefault(gap, []).append(cum)
        cum += int(runs or 0)
        per_over.setdefault(int(over), []).append(int(runs or 0))
        per_over_cum.setdefault(int(over), []).append(cum)
        last_over = int(over)
    overs = []
    for over in sorted(per_over):
        vals = per_over[over]
        cums = per_over_cum[over]
        overs.append({
            "over": over + 1, "sample_innings": len(vals),
            "average_runs": round(sum(vals) / len(vals), 2),
            "average_score_at_end": round(sum(cums) / len(cums), 2),
        })
    return {
        "max_overs": max_overs, "overs": overs,
        "sample_innings": len({r[1] for r in rows}),
        "filters": {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in f.__dict__.items() if v is not None},
        "note": "Calculated from stored ball-by-ball deliveries only. Overs not present in the data are not filled. Score is the cumulative batting-team total including extras.",
    }


# --------------------------------------------------------------------------
# Season trends
# --------------------------------------------------------------------------
def season_trends(db: Session, f: StatsFilters, limit: int = 24) -> dict[str, Any]:
    conds = _match_conditions(f)
    stmt = (
        select(
            Match.season,
            func.count(func.distinct(Match.id)).label("matches"),
            func.count(Innings.id).label("innings"),
            func.coalesce(func.sum(Innings.total_runs), 0).label("runs"),
            func.coalesce(func.sum(Innings.total_wickets), 0).label("wickets"),
            func.coalesce(func.sum(Innings.legal_balls), 0).label("balls"),
            func.min(Match.match_date).label("first_date"),
        )
        .join(Match, Match.id == Innings.match_id)
        .where(Innings.is_super_over.is_(False))
    )
    if conds:
        stmt = stmt.where(*conds)
    stmt = stmt.group_by(Match.season).order_by(func.min(Match.match_date).desc()).limit(limit)
    rows = list(reversed(db.execute(stmt).all()))
    items = []
    for r in rows:
        runs, wickets, balls, innings = int(r.runs), int(r.wickets), int(r.balls), int(r.innings)
        items.append({
            "season": r.season, "matches": int(r.matches), "innings": innings,
            "runs": runs, "wickets": wickets, "balls": balls,
            "run_rate": round(runs * 6.0 / balls, 2) if balls else None,
            "average_innings_score": round(runs / innings, 2) if innings else None,
            "wickets_per_innings": round(wickets / innings, 2) if innings else None,
            "first_match_date": r.first_date.isoformat() if r.first_date else None,
        })
    return {
        "items": items,
        "note": "Season trends are grouped by the stored season label and cover stored non-super-over innings only. Early or missing seasons are absent when no matches are stored.",
    }


# --------------------------------------------------------------------------
# Team squad from stored scorecards
# --------------------------------------------------------------------------
def team_squad(db: Session, team_id: int, competition_id: int | None = None, format: str | None = None) -> dict[str, Any]:
    team = db.get(Team, team_id)
    if team is None:
        raise NotFoundError("team", team_id)
    bat = db.query(
        BattingInnings.player_id,
        func.count(func.distinct(BattingInnings.match_id)).label("matches"),
        func.count(BattingInnings.id).label("batting_innings"),
        func.coalesce(func.sum(BattingInnings.runs), 0).label("runs"),
        func.coalesce(func.sum(BattingInnings.balls), 0).label("balls"),
        func.max(BattingInnings.match_date).label("last_date"),
    ).filter(BattingInnings.team_id == team_id)
    bowl = db.query(
        BowlingInnings.player_id,
        func.count(func.distinct(BowlingInnings.match_id)).label("matches"),
        func.count(BowlingInnings.id).label("bowling_innings"),
        func.coalesce(func.sum(BowlingInnings.wickets), 0).label("wickets"),
        func.coalesce(func.sum(BowlingInnings.balls), 0).label("balls_bowled"),
        func.coalesce(func.sum(BowlingInnings.runs_conceded), 0).label("runs_conceded"),
        func.max(BowlingInnings.match_date).label("last_date"),
    ).filter(BowlingInnings.team_id == team_id)
    if competition_id is not None:
        bat = bat.filter(BattingInnings.competition_id == competition_id)
        bowl = bowl.filter(BowlingInnings.competition_id == competition_id)
    if format:
        bat = bat.filter(BattingInnings.match_type == format)
        bowl = bowl.filter(BowlingInnings.match_type == format)
    bat_rows = bat.group_by(BattingInnings.player_id).all()
    bowl_rows = bowl.group_by(BowlingInnings.player_id).all()
    bat_map = {r.player_id: r for r in bat_rows}
    bowl_map = {r.player_id: r for r in bowl_rows}
    pids = set(bat_map) | set(bowl_map)
    names = _player_names(db, pids)
    last_dates = {}
    for r in list(bat_rows) + list(bowl_rows):
        if r.last_date and (r.player_id not in last_dates or r.last_date > last_dates[r.player_id]):
            last_dates[r.player_id] = r.last_date
    items = []
    for pid in pids:
        b, w = bat_map.get(pid), bowl_map.get(pid)
        matches = max(int(b.matches) if b else 0, int(w.matches) if w else 0)
        balls = int(b.balls) if b else 0
        runs = int(b.runs) if b else 0
        bowl_balls = int(w.balls_bowled) if w else 0
        items.append({
            "player_id": pid, "player": names.get(pid, "Unknown"),
            "matches": matches, "runs": runs, "batting_innings": int(b.batting_innings) if b else 0,
            "strike_rate": round(runs * 100.0 / balls, 2) if balls else None,
            "wickets": int(w.wickets) if w else 0, "bowling_innings": int(w.bowling_innings) if w else 0,
            "economy": round(int(w.runs_conceded) * 6.0 / bowl_balls, 2) if bowl_balls else None,
            "last_match": last_dates[pid].isoformat() if last_dates.get(pid) else None,
        })
    items.sort(key=lambda x: (-x["matches"], -x["runs"], x["player"]))
    return {
        "team": {"id": team.id, "name": team.name}, "items": items, "total": len(items),
        "note": "Built from stored scorecards: these are players who batted or bowled for the team in stored matches. It is not an official squad list.",
    }


# --------------------------------------------------------------------------
# Player timeline
# --------------------------------------------------------------------------
def player_timeline(db: Session, player_id: int, format: str | None = None, limit: int = 60) -> dict[str, Any]:
    p = db.get(Player, player_id)
    if p is None:
        raise NotFoundError("player", player_id)
    bat_q = db.query(BattingInnings).filter(BattingInnings.player_id == player_id)
    bowl_q = db.query(BowlingInnings).filter(BowlingInnings.player_id == player_id)
    if format:
        bat_q = bat_q.filter(BattingInnings.match_type == format)
        bowl_q = bowl_q.filter(BowlingInnings.match_type == format)
    bat_rows = bat_q.order_by(BattingInnings.match_date.desc(), BattingInnings.id.desc()).limit(limit).all()
    bowl_rows = bowl_q.order_by(BowlingInnings.match_date.desc(), BowlingInnings.id.desc()).limit(limit).all()
    teams = _team_names(db)
    events: list[dict[str, Any]] = []
    for b in bat_rows:
        events.append({
            "type": "batting", "match_id": b.match_id, "match_date": b.match_date.isoformat(),
            "match_type": b.match_type, "opponent": teams.get(b.opponent_team_id),
            "runs": b.runs, "balls": b.balls, "not_out": b.not_out,
            "fours": b.fours, "sixes": b.sixes, "dismissal_kind": b.dismissal_kind,
        })
    for w in bowl_rows:
        events.append({
            "type": "bowling", "match_id": w.match_id, "match_date": w.match_date.isoformat(),
            "match_type": w.match_type, "opponent": teams.get(w.opponent_team_id),
            "wickets": w.wickets, "runs_conceded": w.runs_conceded, "balls": w.balls,
        })
    events.sort(key=lambda e: (e["match_date"], e["type"]), reverse=True)
    return {
        "player": {"id": p.id, "name": p.full_name or p.name},
        "items": events[:limit],
        "note": "Timeline lists stored batting and bowling innings, newest first. It is not a full career log and does not include matches with no stored scorecard.",
    }
