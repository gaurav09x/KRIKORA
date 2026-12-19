"""Records and milestones computed from stored records."""
from __future__ import annotations

from collections import Counter
from typing import Any

from sqlalchemy import Integer, cast, func, select
from sqlalchemy.orm import Session

from app.models import BattingInnings, BowlingInnings, Competition, Innings, Match, Player, Team, Wicket
from app.services.stats_queries import (
    RATE_METRIC_MIN_INNINGS,
    StatsFilters,
    batting_leaders,
    bowling_leaders,
    match_category_conditions,
)


def _team_names(db: Session) -> dict[int, str]:
    return dict(db.query(Team.id, Team.name).all())


def _comp_names(db: Session) -> dict[int, str]:
    return dict(db.query(Competition.id, Competition.name).all())


def _player_names(db: Session, ids: list[int]) -> dict[int, str]:
    if not ids:
        return {}
    rows = db.query(Player.id, Player.full_name, Player.name).filter(Player.id.in_(ids)).all()
    return {int(pid): ((full or "").strip() or (short or "").strip()) for pid, full, short in rows if ((full or "").strip() or (short or "").strip())}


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
    if f.date_from is not None:
        conds.append(Match.match_date >= f.date_from)
    if f.date_to is not None:
        conds.append(Match.match_date <= f.date_to)
    if f.category:
        conds.extend(match_category_conditions(f.category))
    return conds


def available_eras(db: Session, f: StatsFilters) -> list[str]:
    """Decades that have at least one stored match in this scope."""
    g = StatsFilters(**{**f.__dict__, "date_from": None, "date_to": None, "season": None})
    stmt = select(func.distinct(cast(func.extract("year", Match.match_date), Integer)))
    conds = _match_conditions(g)
    if conds:
        stmt = stmt.where(*conds)
    years = [int(y) for y in db.execute(stmt).scalars().all() if y is not None]
    return sorted({f"{y // 10 * 10}s" for y in years})


def _apply_innings_filters(stmt, model, f: StatsFilters):
    if f.format:
        stmt = stmt.where(model.match_type == f.format)
    if f.gender:
        stmt = stmt.where(model.gender == f.gender)
    if f.competition_id is not None:
        stmt = stmt.where(model.competition_id == f.competition_id)
    if f.date_from is not None:
        stmt = stmt.where(model.match_date >= f.date_from)
    if f.date_to is not None:
        stmt = stmt.where(model.match_date <= f.date_to)
    if f.season is not None or f.category:
        stmt = stmt.join(Match, Match.id == model.match_id)
    if f.season is not None:
        stmt = stmt.where(Match.season == f.season)
    if f.category:
        stmt = stmt.where(*match_category_conditions(f.category))
    return stmt


def highest_scores(db: Session, f: StatsFilters, limit: int = 10) -> list[dict[str, Any]]:
    stmt = select(BattingInnings, func.coalesce(func.nullif(func.trim(Player.full_name), ""), Player.name).label("player_name")).join(Player, Player.id == BattingInnings.player_id)
    stmt = _apply_innings_filters(stmt, BattingInnings, f)
    stmt = stmt.order_by(BattingInnings.runs.desc(), BattingInnings.balls.asc()).limit(limit)
    teams, comps = _team_names(db), _comp_names(db)
    out = []
    for row in db.execute(stmt).all():
        bi: BattingInnings = row[0]
        out.append({
            "player_id": bi.player_id, "player": row.player_name, "runs": bi.runs,
            "score_text": f"{bi.runs}{'*' if bi.not_out else ''}",
            "opponent": teams.get(bi.opponent_team_id), "match_id": bi.match_id,
            "match_date": bi.match_date.isoformat(), "match_type": bi.match_type,
            "competition": comps.get(bi.competition_id),
        })
    return out


def best_bowling_innings(db: Session, f: StatsFilters, limit: int = 10) -> list[dict[str, Any]]:
    stmt = select(BowlingInnings, func.coalesce(func.nullif(func.trim(Player.full_name), ""), Player.name).label("player_name")).join(Player, Player.id == BowlingInnings.player_id)
    stmt = _apply_innings_filters(stmt, BowlingInnings, f)
    stmt = stmt.order_by(BowlingInnings.wickets.desc(), BowlingInnings.runs_conceded.asc(), BowlingInnings.balls.asc()).limit(limit)
    teams, comps = _team_names(db), _comp_names(db)
    out = []
    for row in db.execute(stmt).all():
        bw: BowlingInnings = row[0]
        out.append({
            "player_id": bw.player_id, "player": row.player_name,
            "figures": f"{bw.wickets}/{bw.runs_conceded}",
            "opponent": teams.get(bw.opponent_team_id), "match_id": bw.match_id,
            "match_date": bw.match_date.isoformat(), "match_type": bw.match_type,
            "competition": comps.get(bw.competition_id),
        })
    return out


def fielding_records(db: Session, f: StatsFilters, limit: int = 10) -> dict[str, list[dict[str, Any]]]:
    """Most catches and most stumpings. Catches exclude caught-and-bowled."""
    stmt = select(Wicket.kind, Wicket.fielder_ids).join(Match, Match.id == Wicket.match_id).where(
        Wicket.kind.in_(("caught", "stumped", "stumping"))
    )
    conds = _match_conditions(f)
    if conds:
        stmt = stmt.where(*conds)
    catches: Counter[int] = Counter()
    stumpings: Counter[int] = Counter()
    for kind, fielder_ids in db.execute(stmt).all():
        if not fielder_ids or not isinstance(fielder_ids, list):
            continue
        fielder = fielder_ids[0]
        if not isinstance(fielder, int):
            continue
        (catches if kind == "caught" else stumpings)[fielder] += 1
    out: dict[str, list[dict[str, Any]]] = {}
    for key, counter in (("most_catches", catches), ("most_stumpings", stumpings)):
        top = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]
        names = _player_names(db, [pid for pid, _ in top])
        out[key] = [
            {"rank": i, "player_id": pid, "player_name": names.get(pid, "Unknown"), "value": count}
            for i, (pid, count) in enumerate(top, start=1)
        ]
    return out


def highest_team_totals(db: Session, f: StatsFilters, limit: int = 10) -> list[dict[str, Any]]:
    stmt = (
        select(Innings, Match)
        .join(Match, Match.id == Innings.match_id)
        .where(Innings.is_super_over.is_(False), Innings.total_runs > 0)
    )
    conds = _match_conditions(f)
    if conds:
        stmt = stmt.where(*conds)
    stmt = stmt.order_by(Innings.total_runs.desc(), Innings.legal_balls.desc()).limit(limit)
    teams, comps = _team_names(db), _comp_names(db)
    from app.statistics.engine import balls_to_overs
    out = []
    for inn, m in db.execute(stmt).all():
        out.append({
            "team": teams.get(inn.batting_team_id, "Unknown"),
            "opponent": teams.get(inn.bowling_team_id),
            "match_id": m.id,
            "score_text": f"{inn.total_runs}/{inn.total_wickets}",
            "overs": balls_to_overs(inn.legal_balls),
            "match_date": m.match_date.isoformat(), "match_type": m.match_type,
            "competition": comps.get(m.competition_id),
        })
    return out


def biggest_wins(db: Session, f: StatsFilters, by: str, limit: int = 10) -> list[dict[str, Any]]:
    col = Match.outcome_by_runs if by == "runs" else Match.outcome_by_wickets
    stmt = select(Match).where(Match.outcome_result == "win", col.isnot(None))
    conds = _match_conditions(f)
    if conds:
        stmt = stmt.where(*conds)
    stmt = stmt.order_by(col.desc(), Match.match_date.asc()).limit(limit)
    teams, comps = _team_names(db), _comp_names(db)
    out = []
    for m in db.execute(stmt).scalars().all():
        winner_id = m.winner_team_id
        opp_id = m.team2_id if winner_id == m.team1_id else m.team1_id
        margin_value = m.outcome_by_runs if by == "runs" else m.outcome_by_wickets
        out.append({
            "team": teams.get(winner_id, "Unknown"),
            "opponent": teams.get(opp_id),
            "match_id": m.id,
            "margin": f"{margin_value} {'runs' if by == 'runs' else 'wickets'}",
            "match_date": m.match_date.isoformat(), "match_type": m.match_type,
            "competition": comps.get(m.competition_id),
        })
    return out


def most_player_of_match(db: Session, f: StatsFilters, limit: int = 10) -> list[dict[str, Any]]:
    stmt = select(Match.player_of_match_ids).where(Match.player_of_match_ids.isnot(None))
    conds = _match_conditions(f)
    if conds:
        stmt = stmt.where(*conds)
    counts: Counter[int] = Counter()
    for (ids,) in db.execute(stmt).all():
        if isinstance(ids, list):
            for pid in {p for p in ids if isinstance(p, int)}:
                counts[pid] += 1
    top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]
    names = _player_names(db, [pid for pid, _ in top])
    return [
        {"rank": i, "player_id": pid, "player_name": names.get(pid, "Unknown"), "value": count}
        for i, (pid, count) in enumerate(top, start=1)
    ]


def records_overview(db: Session, f: StatsFilters, limit: int = 10) -> dict[str, Any]:
    fielding = fielding_records(db, f, limit=limit)
    return {
        "filters": {k: v for k, v in f.__dict__.items() if v is not None},
        "eras": available_eras(db, f),
        "most_runs": batting_leaders(db, f, "runs", limit=limit),
        "most_wickets": bowling_leaders(db, f, "wickets", limit=limit),
        "highest_scores": highest_scores(db, f, limit=limit),
        "best_bowling": best_bowling_innings(db, f, limit=limit),
        "most_sixes": batting_leaders(db, f, "sixes", limit=limit),
        "most_fours": batting_leaders(db, f, "fours", limit=limit),
        "most_hundreds": batting_leaders(db, f, "hundreds", limit=limit),
        "most_fifties": batting_leaders(db, f, "fifties", limit=limit),
        "most_ducks": batting_leaders(db, f, "ducks", limit=limit),
        "most_catches": fielding["most_catches"],
        "most_stumpings": fielding["most_stumpings"],
        "most_player_of_match": most_player_of_match(db, f, limit=limit),
        "highest_team_totals": highest_team_totals(db, f, limit=limit),
        "biggest_wins_runs": biggest_wins(db, f, "runs", limit=limit),
        "biggest_wins_wickets": biggest_wins(db, f, "wickets", limit=limit),
        "note": (
            f"All records are computed from stored matches only. Average and strike rate lists need at least "
            f"{RATE_METRIC_MIN_INNINGS} innings. Catches and stumpings use stored scorecards with fielder names. "
            "They are not official ICC record lists."
        ),
    }
