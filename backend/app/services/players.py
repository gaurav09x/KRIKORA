"""Player profile, statistics and comparison services."""
from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import (
    BattingInnings,
    BowlingInnings,
    Competition,
    Match,
    Player,
    PlayerAlias,
    Team,
    Venue,
)
from app.services.stats_queries import (
    StatsFilters,
    batting_totals,
    best_bowling_detail,
    bowling_totals,
    highest_score_detail,
    _player_names,
)


def player_summary(p: Player) -> dict[str, Any]:
    return {
        "id": p.id, "name": p.name, "unique_name": p.unique_name or p.name,
        "full_name": p.full_name,
        "cricsheet_id": p.cricsheet_id, "country": p.country,
        "date_of_birth": p.date_of_birth.isoformat() if p.date_of_birth else None,
        "photo_url": p.photo_url, "photo_credit": p.photo_credit,
        "batting_style": p.batting_style, "bowling_style": p.bowling_style,
        "playing_role": p.playing_role,
        "identifier_sources": p.identifier_sources or {},
        "data_sources": p.data_sources or [],
    }


def list_players(db: Session, q: str | None = None, page: int = 1, page_size: int = 20,
                 format: str | None = None, gender: str | None = None) -> dict[str, Any]:
    stmt = db.query(Player)
    if q:
        like = f"%{q.lower().strip()}%"
        alias_ids = db.query(PlayerAlias.player_id).filter(PlayerAlias.normalized_alias.like(like))
        stmt = stmt.filter(or_(func.lower(Player.name).like(like),
                               func.lower(func.coalesce(Player.full_name, '')).like(like),
                               Player.id.in_(alias_ids)))
    if format:
        sub_b = db.query(BattingInnings.player_id).filter(BattingInnings.match_type == format)
        sub_bw = db.query(BowlingInnings.player_id).filter(BowlingInnings.match_type == format)
        stmt = stmt.filter(or_(Player.id.in_(sub_b), Player.id.in_(sub_bw)))
    if gender:
        sub_b = db.query(BattingInnings.player_id).filter(BattingInnings.gender == gender)
        sub_bw = db.query(BowlingInnings.player_id).filter(BowlingInnings.gender == gender)
        stmt = stmt.filter(or_(Player.id.in_(sub_b), Player.id.in_(sub_bw)))
    total = stmt.count()
    order = [Player.name.asc()]
    if q:
        first = q.lower().strip()
        like_name = func.lower(Player.name)
        like_full = func.lower(func.coalesce(Player.full_name, ''))
        from sqlalchemy import case, select
        innings_count = (
            select(func.count(BattingInnings.id))
            .where(BattingInnings.player_id == Player.id)
            .correlate(Player)
            .scalar_subquery()
        )
        order = [
            case(
                (like_full == first, 0),
                (like_full.like(f"{first}%"), 1),
                (like_name == first, 2),
                (like_name.like(f"{first}%"), 3),
                (like_full.like(f"%{first}%"), 4),
                (like_name.like(f"%{first}%"), 5),
                else_=6,
            ).asc(),
            func.coalesce(innings_count, 0).desc(),
            case((func.trim(func.coalesce(Player.full_name, '')) != '', 0), else_=1).asc(),
            Player.name.asc(),
        ]
    rows = stmt.order_by(*order).offset((page - 1) * page_size).limit(page_size).all()
    items = [player_summary(p) for p in rows]
    # Add match counts in one grouped query
    if rows:
        ids = [p.id for p in rows]
        bat_counts = dict(
            db.query(BattingInnings.player_id, func.count(func.distinct(BattingInnings.match_id)))
            .filter(BattingInnings.player_id.in_(ids)).group_by(BattingInnings.player_id).all()
        )
        bowl_counts = dict(
            db.query(BowlingInnings.player_id, func.count(func.distinct(BowlingInnings.match_id)))
            .filter(BowlingInnings.player_id.in_(ids)).group_by(BowlingInnings.player_id).all()
        )
        runs_by = dict(
            db.query(BattingInnings.player_id, func.coalesce(func.sum(BattingInnings.runs), 0))
            .filter(BattingInnings.player_id.in_(ids)).group_by(BattingInnings.player_id).all()
        )
        wkts_by = dict(
            db.query(BowlingInnings.player_id, func.coalesce(func.sum(BowlingInnings.wickets), 0))
            .filter(BowlingInnings.player_id.in_(ids)).group_by(BowlingInnings.player_id).all()
        )
        for it in items:
            pid = it["id"]
            it["matches"] = max(bat_counts.get(pid, 0), bowl_counts.get(pid, 0))
            it["career_runs"] = int(runs_by.get(pid, 0))
            it["career_wickets"] = int(wkts_by.get(pid, 0))
    return {"items": items, "page": page, "page_size": page_size, "total": total, "pages": (total + page_size - 1) // page_size}


def _get_player(db: Session, player_id: int) -> Player:
    p = db.get(Player, player_id)
    if p is None:
        raise NotFoundError("player", player_id)
    return p


def player_profile(db: Session, player_id: int) -> dict[str, Any]:
    p = _get_player(db, player_id)
    aliases = db.query(PlayerAlias).filter(PlayerAlias.player_id == player_id).order_by(PlayerAlias.alias).all()
    # aggregate per format
    from sqlalchemy import case as sa_case, func as sa_func, select as sa_select
    bat_rows = db.execute(
        sa_select(
            BattingInnings.match_type.label("match_type"),
            sa_func.count(BattingInnings.id).label("innings"),
            sa_func.coalesce(sa_func.sum(BattingInnings.runs), 0).label("runs"),
            sa_func.coalesce(sa_func.sum(BattingInnings.balls), 0).label("balls"),
            sa_func.coalesce(sa_func.sum(BattingInnings.fours), 0).label("fours"),
            sa_func.coalesce(sa_func.sum(BattingInnings.sixes), 0).label("sixes"),
            sa_func.coalesce(sa_func.sum(sa_case((BattingInnings.not_out.is_(True), 1), else_=0)), 0).label("not_outs"),
            sa_func.coalesce(sa_func.sum(sa_case((BattingInnings.runs >= 100, 1), else_=0)), 0).label("hundreds"),
            sa_func.coalesce(sa_func.sum(sa_case((BattingInnings.runs >= 50, 1), else_=0)), 0).label("fifties"),
            sa_func.coalesce(sa_func.max(BattingInnings.runs), 0).label("high_score"),
            sa_func.min(BattingInnings.match_date).label("first_match"),
            sa_func.max(BattingInnings.match_date).label("last_match"),
            sa_func.count(sa_func.distinct(BattingInnings.match_id)).label("matches"),
        ).where(BattingInnings.player_id == player_id).group_by(BattingInnings.match_type)
    ).mappings().all()
    bowl_rows = db.execute(
        sa_select(
            BowlingInnings.match_type.label("match_type"),
            sa_func.count(BowlingInnings.id).label("innings"),
            sa_func.coalesce(sa_func.sum(BowlingInnings.balls), 0).label("balls"),
            sa_func.coalesce(sa_func.sum(BowlingInnings.runs_conceded), 0).label("runs_conceded"),
            sa_func.coalesce(sa_func.sum(BowlingInnings.wickets), 0).label("wickets"),
            sa_func.coalesce(sa_func.sum(BowlingInnings.maidens), 0).label("maidens"),
            sa_func.count(sa_func.distinct(BowlingInnings.match_id)).label("matches"),
            sa_func.min(BowlingInnings.match_date).label("first_match"),
            sa_func.max(BowlingInnings.match_date).label("last_match"),
        ).where(BowlingInnings.player_id == player_id).group_by(BowlingInnings.match_type)
    ).mappings().all()
    from app.statistics.engine import balls_to_overs, batting_average, bowling_average, bowling_strike_rate, economy_rate, strike_rate
    by_format: dict[str, dict[str, Any]] = {}
    matches_by_format: dict[str, int] = {}
    for r in bat_rows:
        fmt = r["match_type"]
        by_format.setdefault(fmt, {})["batting"] = {
            "matches": int(r["matches"]), "innings": int(r["innings"]), "runs": int(r["runs"]),
            "balls_faced": int(r["balls"]), "not_outs": int(r["not_outs"]),
            "dismissals": int(r["innings"]) - int(r["not_outs"]),
            "average": batting_average(int(r["runs"]), int(r["innings"]) - int(r["not_outs"])),
            "strike_rate": strike_rate(int(r["runs"]), int(r["balls"])),
            "fours": int(r["fours"]), "sixes": int(r["sixes"]), "high_score": int(r["high_score"]),
            "hundreds": int(r["hundreds"]), "fifties": int(r["fifties"]),
            "first_match": r["first_match"].isoformat() if r["first_match"] else None,
            "last_match": r["last_match"].isoformat() if r["last_match"] else None,
        }
        matches_by_format[fmt] = max(matches_by_format.get(fmt, 0), int(r["matches"]))
    for r in bowl_rows:
        fmt = r["match_type"]
        by_format.setdefault(fmt, {})["bowling"] = {
            "matches": int(r["matches"]), "innings": int(r["innings"]), "balls": int(r["balls"]),
            "overs": balls_to_overs(int(r["balls"])), "runs_conceded": int(r["runs_conceded"]),
            "wickets": int(r["wickets"]), "maidens": int(r["maidens"]),
            "average": bowling_average(int(r["runs_conceded"]), int(r["wickets"])),
            "economy": economy_rate(int(r["runs_conceded"]), int(r["balls"])),
            "strike_rate": bowling_strike_rate(int(r["balls"]), int(r["wickets"])),
            "first_match": r["first_match"].isoformat() if r["first_match"] else None,
            "last_match": r["last_match"].isoformat() if r["last_match"] else None,
        }
        matches_by_format[fmt] = max(matches_by_format.get(fmt, 0), int(r["matches"]))
    for fmt, data in by_format.items():
        if "batting" in data:
            data["batting"]["matches"] = matches_by_format.get(fmt, data["batting"]["matches"])
        if "bowling" in data:
            data["bowling"]["matches"] = matches_by_format.get(fmt, data["bowling"]["matches"])

    best_bat = highest_score_detail(db, StatsFilters(player_id=player_id))
    best_bowl = best_bowling_detail(db, StatsFilters(player_id=player_id))
    recent_bat = _recent_batting(db, player_id, 10)
    recent_bowl = _recent_bowling(db, player_id, 10)
    date_range = db.query(func.min(BattingInnings.match_date), func.max(BattingInnings.match_date)).filter(
        BattingInnings.player_id == player_id).first()
    from app.services.analysis import player_timeline
    tl = player_timeline(db, player_id, limit=24)
    return {
        **player_summary(p),
        "timeline": tl["items"],
        "aliases": [{"alias": a.alias, "source": a.source, "verified": a.verified} for a in aliases],
        "career_by_format": [
            {"format": fmt, **data} for fmt, data in sorted(by_format.items(), key=lambda x: -matches_by_format.get(x[0], 0))
        ],
        "records": {
            "highest_score": best_bat, "best_bowling": best_bowl,
        },
        "recent_batting": recent_bat,
        "recent_bowling": recent_bowl,
        "data_coverage": {
            "first_match_date": date_range[0].isoformat() if date_range and date_range[0] else None,
            "last_match_date": date_range[1].isoformat() if date_range and date_range[1] else None,
            "note": "Statistics cover only the matches currently stored in KRIKORA (imported Cricsheet archives). They may be incomplete for formats or competitions not yet imported.",
        },
    }


def _recent_batting(db: Session, player_id: int, limit: int = 10) -> list[dict[str, Any]]:
    rows = (
        db.query(BattingInnings, Match)
        .join(Match, Match.id == BattingInnings.match_id)
        .filter(BattingInnings.player_id == player_id)
        .order_by(BattingInnings.match_date.desc(), BattingInnings.id.desc())
        .limit(limit).all()
    )
    teams = {t.id: t.name for t in db.query(Team).all()}
    return [{
        "match_id": m.id, "match_date": bi.match_date.isoformat(), "match_type": bi.match_type,
        "opponent": teams.get(bi.opponent_team_id, "Unknown"),
        "runs": bi.runs, "balls": bi.balls, "fours": bi.fours, "sixes": bi.sixes,
        "not_out": bi.not_out, "dismissal_kind": bi.dismissal_kind,
        "outcome_text": m.outcome_text,
    } for bi, m in rows]


def _recent_bowling(db: Session, player_id: int, limit: int = 10) -> list[dict[str, Any]]:
    rows = (
        db.query(BowlingInnings, Match)
        .join(Match, Match.id == BowlingInnings.match_id)
        .filter(BowlingInnings.player_id == player_id)
        .order_by(BowlingInnings.match_date.desc(), BowlingInnings.id.desc())
        .limit(limit).all()
    )
    teams = {t.id: t.name for t in db.query(Team).all()}
    from app.statistics.engine import balls_to_overs
    return [{
        "match_id": m.id, "match_date": bw.match_date.isoformat(), "match_type": bw.match_type,
        "opponent": teams.get(bw.opponent_team_id, "Unknown"),
        "overs": balls_to_overs(bw.balls), "runs_conceded": bw.runs_conceded, "wickets": bw.wickets,
        "economy": round(bw.runs_conceded / (bw.balls / 6), 2) if bw.balls else None,
        "maidens": bw.maidens,
    } for bw, m in rows]


def _resolve_group_names(db: Session, items: list[dict[str, Any]], group_by: str) -> None:
    keys = [it["group_key"] for it in items if it.get("group_key") is not None]
    names: dict[Any, str] = {}
    if group_by == "opponent" or group_by == "team":
        names = dict(db.query(Team.id, Team.name).filter(Team.id.in_(keys)).all())
    elif group_by == "venue":
        names = dict(db.query(Venue.id, Venue.name).filter(Venue.id.in_(keys)).all())
    elif group_by == "competition":
        names = dict(db.query(Competition.id, Competition.name).filter(Competition.id.in_(keys)).all())
    elif group_by == "season":
        names = {k: str(k) for k in keys}
    for it in items:
        it["group_name"] = names.get(it.get("group_key"), str(it.get("group_key"))) if group_by else None
        it.pop("group_key", None)


def player_stats(db: Session, player_id: int, filters: StatsFilters) -> dict[str, Any]:
    p = _get_player(db, player_id)
    f = StatsFilters(**{**filters.__dict__, "player_id": player_id})
    bat = batting_totals(db, f)
    bowl = bowling_totals(db, f)
    splits: dict[str, list[dict[str, Any]]] = {}
    for group in ("format", "opponent", "venue", "season", "competition", "team"):
        b = batting_totals(db, f, group_by=group)
        _resolve_group_names(db, b, group)
        w = bowling_totals(db, f, group_by=group)
        _resolve_group_names(db, w, group)
        splits[group] = []
        b_map = {x["group_name"]: x for x in b} if group != "season" else {}
        w_map = {x["group_name"]: x for x in w} if group != "season" else {}
        if group == "season":
            # seasons need Match join names; handled separately below
            continue
        for name in sorted(set(b_map) | set(w_map), key=str):
            splits[group].append({"name": name, "batting": b_map.get(name), "bowling": w_map.get(name)})
    # Season splits via Match join
    b_season = _batting_by_season(db, f)
    w_season = _bowling_by_season(db, f)
    splits["season"] = [
        {"name": s, "batting": b_season.get(s), "bowling": w_season.get(s)} for s in sorted(set(b_season) | set(w_season))
    ]
    # Head to head (opponent) already in splits["opponent"]
    return {
        "player": player_summary(p),
        "filters": _filters_echo(f),
        "batting": bat[0] if bat and bat[0]["innings"] > 0 else None,
        "bowling": bowl[0] if bowl and bowl[0]["innings"] > 0 else None,
        "splits": splits,
        "sample_note": "All figures are aggregated from stored innings records in the selected scope. Empty figures mean no matching records were imported; they do not prove the player never played.",
    }


def _filters_echo(f: StatsFilters) -> dict[str, Any]:
    return {k: (v.isoformat() if isinstance(v, date) else v) for k, v in f.__dict__.items() if v is not None}


def _batting_by_season(db: Session, f: StatsFilters) -> dict[str, dict[str, Any]]:
    from sqlalchemy import case, func, select
    from app.services.stats_queries import batting_agg_columns, format_batting, _innings_conditions
    conds = _innings_conditions(BattingInnings, f, True)
    stmt = (
        select(Match.season.label("season"), *batting_agg_columns())
        .join(Match, Match.id == BattingInnings.match_id)
        .where(*conds).group_by(Match.season)
    )
    out = {}
    for r in db.execute(stmt).all():
        item = format_batting(r)
        if f.player_id is not None:
            hs = highest_score_detail(db, StatsFilters(**{**f.__dict__, "season": r.season}))
            if hs:
                item["high_score"] = hs["runs"]
                item["high_score_not_out"] = hs["not_out"]
                item["highest_score_text"] = hs["score"]
        out[str(r.season)] = item
    return out


def _bowling_by_season(db: Session, f: StatsFilters) -> dict[str, dict[str, Any]]:
    from sqlalchemy import select
    from app.services.stats_queries import bowling_agg_columns, format_bowling, _innings_conditions
    conds = _innings_conditions(BowlingInnings, f, True)
    stmt = (
        select(Match.season.label("season"), *bowling_agg_columns())
        .join(Match, Match.id == BowlingInnings.match_id)
        .where(*conds).group_by(Match.season)
    )
    out = {}
    for r in db.execute(stmt).all():
        item = format_bowling(r)
        if f.player_id is not None:
            best = best_bowling_detail(db, StatsFilters(**{**f.__dict__, "season": r.season}))
            if best:
                item["best_bowling"] = best["figures"]
        out[str(r.season)] = item
    return out


def compare_players(db: Session, player_ids: list[int], filters: StatsFilters) -> dict[str, Any]:
    if len(player_ids) < 2:
        from app.core.errors import BadRequestError
        raise BadRequestError("Provide at least two player ids to compare")
    players = []
    for pid in player_ids[:5]:
        p = _get_player(db, pid)
        f = StatsFilters(**{**filters.__dict__, "player_id": pid})
        bat = batting_totals(db, f)
        bowl = bowling_totals(db, f)
        players.append({
            "player": player_summary(p),
            "batting": bat[0] if bat else None,
            "bowling": bowl[0] if bowl else None,
        })
    return {
        "filters": _filters_echo(filters),
        "players": players,
        "note": "Comparisons use only stored matches in the selected scope. Check each player's innings count before comparing averages or strike rates.",
    }
