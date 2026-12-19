"""Match listing and match-centre service."""
from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, aliased

from app.core.errors import BadRequestError, NotFoundError
from app.models import (
    BattingInnings,
    BowlingInnings,
    Competition,
    CompetitionSeason,
    DataSource,
    Delivery,
    Innings,
    Match,
    Partnership,
    Player,
    Team,
    Venue,
)
from app.services.insight_core import player_names
from app.statistics.engine import analyze_innings, balls_to_overs, economy_rate, strike_rate


def _team_name_maps(db: Session, ids: set[int]) -> dict[int, str]:
    if not ids:
        return {}
    return dict(db.query(Team.id, Team.name).filter(Team.id.in_(ids)).all())


def _team_country_map(db: Session, ids: set[int]) -> dict[int, str | None]:
    if not ids:
        return {}
    return dict(db.query(Team.id, Team.country).filter(Team.id.in_(ids)).all())


def _innings_summaries(db: Session, match_ids: list[int]) -> dict[int, list[dict[str, Any]]]:
    if not match_ids:
        return {}
    teams = {t.id: t.name for t in db.query(Team).all()}
    rows = db.query(Innings).filter(Innings.match_id.in_(match_ids)).order_by(Innings.match_id, Innings.innings_number).all()
    out: dict[int, list[dict[str, Any]]] = {}
    for inn in rows:
        out.setdefault(inn.match_id, []).append({
            "innings_number": inn.innings_number,
            "batting_team_id": inn.batting_team_id,
            "batting_team": teams.get(inn.batting_team_id, "Unknown"),
            "total_runs": inn.total_runs,
            "wickets": inn.total_wickets,
            "overs": balls_to_overs(inn.legal_balls),
            "legal_balls": inn.legal_balls,
            "extras": inn.extras,
            "is_super_over": inn.is_super_over,
            "declared": inn.declared,
            "forfeited": inn.forfeited,
            "text": _innings_text(inn, teams.get(inn.batting_team_id, "Unknown")),
        })
    return out


def _innings_text(inn: Innings, team_name: str) -> str:
    overs = balls_to_overs(inn.legal_balls)
    if inn.forfeited:
        return f"{team_name} forfeited"
    suffix = " d" if inn.declared else ""
    if inn.total_wickets >= 10:
        return f"{team_name} {inn.total_runs} all out ({overs} ov)"
    return f"{team_name} {inn.total_runs}/{inn.total_wickets} ({overs} ov){suffix}"


def serialize_match_summary(m: Match, teams: dict[int, str], comps: dict[int, str], venues: dict[int, str],
                            innings: list[dict[str, Any]], source_names: dict[int, str],
                            venue_countries: dict[int, str | None] | None = None,
                            team_countries: dict[int, str | None] | None = None) -> dict[str, Any]:
    venue_countries = venue_countries or {}
    team_countries = team_countries or {}
    return {
        "id": m.id,
        "source_match_id": m.source_match_id,
        "match_date": m.match_date.isoformat() if m.match_date else None,
        "match_type": m.match_type,
        "match_type_number": m.match_type_number,
        "gender": m.gender,
        "team_type": m.team_type,
        "season": m.season,
        "competition": {"id": m.competition_id, "name": comps.get(m.competition_id) if m.competition_id else None},
        "event_match_number": m.event_match_number,
        "event_stage": m.event_stage,
        "venue": {"id": m.venue_id, "name": venues.get(m.venue_id) if m.venue_id else m.venue_raw,
                  "country": venue_countries.get(m.venue_id) if m.venue_id else None},
        "country": venue_countries.get(m.venue_id) if m.venue_id else None,
        "city": m.city,
        "teams": [
            {"id": m.team1_id, "name": teams.get(m.team1_id, "Unknown"), "country": team_countries.get(m.team1_id)},
            {"id": m.team2_id, "name": teams.get(m.team2_id, "Unknown"), "country": team_countries.get(m.team2_id)},
        ],
        "winner_team_id": m.winner_team_id,
        "outcome_result": m.outcome_result,
        "outcome_text": m.outcome_text,
        "outcome_method": m.outcome_method,
        "innings": innings,
        "has_ball_by_ball": m.has_ball_by_ball,
        "data_completeness": m.data_completeness,
        "verification_status": m.verification_status,
        "source": {"slug": source_names.get(m.source_id), "name": source_names.get(m.source_id)},
        "record_type": "OFFICIAL",
    }


# Keywords that mark a club competition as a franchise/T20 league rather than
# domestic first-class or one-day cricket. Heuristic, based on competition names
# stored from Cricsheet.
LEAGUE_KEYWORDS = (
    "premier league", "big bash league", "super smash", "the hundred",
    "international league t20", "major league cricket", "sa20", "super league",
    "blast", "fairbreak", "t20 challenge", "t20 blaze", "hrv cup",
    "hrv twenty20", "csa pro20",
)
CATEGORY_CODES = ("international", "league", "domestic")


def _parse_categories(category: str | None) -> list[str]:
    if not category:
        return []
    codes = [c.strip().lower() for c in category.split(",") if c.strip()]
    unknown = [c for c in codes if c not in CATEGORY_CODES]
    if unknown:
        raise BadRequestError(
            f"Unknown category: {', '.join(unknown)}. Use international, league or domestic.")
    return codes


def _league_competition_ids():
    return select(Competition.id).where(
        Competition.competition_type == "club",
        or_(*[Competition.name.ilike(f"%{kw}%") for kw in LEAGUE_KEYWORDS]),
    )


def list_matches(
    db: Session,
    *,
    format: str | None = None,
    gender: str | None = None,
    team_id: int | None = None,
    competition_id: int | None = None,
    season: str | None = None,
    venue_id: int | None = None,
    country: str | None = None,
    category: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    team_type: str | None = None,
    has_result: bool | None = None,
    sort: str = "date_desc",
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    conds = []
    categories = _parse_categories(category)
    if categories:
        league_ids = _league_competition_ids()
        parts = []
        if "international" in categories:
            parts.append(Match.team_type == "international")
        if "league" in categories:
            parts.append(and_(Match.team_type == "club", Match.competition_id.in_(league_ids)))
        if "domestic" in categories:
            parts.append(and_(Match.team_type == "club", Match.competition_id.not_in(league_ids)))
        conds.append(or_(*parts))
    if format:
        conds.append(Match.match_type == format)
    if gender:
        conds.append(Match.gender == gender)
    if team_id is not None:
        conds.append(or_(Match.team1_id == team_id, Match.team2_id == team_id))
    if competition_id is not None:
        conds.append(Match.competition_id == competition_id)
    if season:
        conds.append(Match.season == season)
    if venue_id is not None:
        conds.append(Match.venue_id == venue_id)
    if country:
        conds.append(Match.venue_id.in_(select(Venue.id).where(Venue.country == country)))
    if date_from:
        conds.append(Match.match_date >= date_from)
    if date_to:
        conds.append(Match.match_date <= date_to)
    if team_type:
        conds.append(Match.team_type == team_type)
    if has_result is True:
        conds.append(Match.winner_team_id.isnot(None))
    elif has_result is False:
        conds.append(Match.winner_team_id.is_(None))

    total = db.query(func.count(Match.id)).filter(*conds).scalar() or 0
    order = Match.match_date.desc() if sort != "date_asc" else Match.match_date.asc()
    rows = (
        db.query(Match).filter(*conds)
        .order_by(order, Match.id.desc() if sort != "date_asc" else Match.id.asc())
        .offset((page - 1) * page_size).limit(page_size).all()
    )
    ids = [m.id for m in rows]
    team_ids = {m.team1_id for m in rows} | {m.team2_id for m in rows} | {m.winner_team_id for m in rows if m.winner_team_id}
    teams = _team_name_maps(db, team_ids)
    team_countries = _team_country_map(db, team_ids)
    comps = dict(db.query(Competition.id, Competition.name).filter(Competition.id.in_({m.competition_id for m in rows if m.competition_id})).all()) if rows else {}
    venue_rows = db.query(Venue.id, Venue.name, Venue.country).filter(Venue.id.in_({m.venue_id for m in rows if m.venue_id})).all() if rows else []
    venues = {vid: name for vid, name, _ in venue_rows}
    venue_countries = {vid: country for vid, _, country in venue_rows}
    sources = dict(db.query(DataSource.id, DataSource.slug).all())
    innings = _innings_summaries(db, ids)
    items = [serialize_match_summary(m, teams, comps, venues, innings.get(m.id, []), sources, venue_countries, team_countries) for m in rows]
    return {"items": items, "page": page, "page_size": page_size, "total": total, "pages": (total + page_size - 1) // page_size if page_size else 0}


FORMAT_LABELS = {
    "Test": "Test",
    "ODI": "ODI",
    "T20": "T20I",
    "IT20": "T20 (other)",
    "MDM": "Multi-day",
    "ODM": "One-day (other)",
}


def match_options(db: Session) -> dict[str, Any]:
    """Formats and countries that exist in the stored match data (for filter chips)."""
    format_rows = (
        db.query(Match.match_type, func.count(Match.id))
        .group_by(Match.match_type).order_by(func.count(Match.id).desc()).all()
    )
    formats = [
        {"code": code, "label": FORMAT_LABELS.get(code, code), "matches": count}
        for code, count in format_rows
    ]
    country_rows = (
        db.query(Venue.country, func.count(Match.id))
        .join(Match, Match.venue_id == Venue.id)
        .filter(Venue.country.isnot(None))
        .group_by(Venue.country).order_by(func.count(Match.id).desc()).all()
    )
    countries = [{"name": name, "matches": count} for name, count in country_rows]
    return {
        "formats": formats,
        "countries": countries,
        "note": "Country is the host country of the match, derived from the venue city (GeoNames CC BY 4.0 + curated cricket venue map). Matches with an unresolved venue have no country.",
    }


def _delivery_dict(d: Delivery, names: dict[int, str]) -> dict[str, Any]:
    return {
        "over_number": d.over_number, "ball_in_over": d.ball_in_over, "actual_delivery": d.actual_delivery,
        "batter": names.get(d.batter_id, "Unknown"), "non_striker": names.get(d.non_striker_id, "Unknown"),
        "bowler": names.get(d.bowler_id, "Unknown"),
        "batter_runs": d.batter_runs, "extra_runs": d.extra_runs, "total_runs": d.total_runs,
        "extras": d.extras or {},
        "wickets": list(d.extras.get("_wickets", [])) if isinstance(d.extras, dict) else [],
    }


def _scorecard_from_rows(bat_rows: list[BattingInnings], bowl_rows: list[BowlingInnings],
                         part_rows: list[Partnership], names: dict[int, str],
                         total_runs: int, total_wickets: int, legal_balls: int,
                         extras: dict[str, Any], balls_per_over: int) -> dict[str, Any]:
    """Build a scorecard block from stored innings rows when no deliveries exist."""
    batting = [{
        "player": names.get(b.player_id, "Unknown"), "position": b.position or 0,
        "runs": b.runs, "balls": b.balls, "fours": b.fours, "sixes": b.sixes, "dots": b.dots,
        "not_out": b.not_out, "dismissal_kind": b.dismissal_kind or "",
        "bowler": names.get(b.bowler_id, "") if b.bowler_id else "",
        "fielders": [names.get(fid, "Unknown") for fid in (b.fielder_ids or [])],
        "batted": b.batted, "strike_rate": strike_rate(b.runs, b.balls),
    } for b in bat_rows]
    bowling = [{
        "player": names.get(b.player_id, "Unknown"), "overs": balls_to_overs(b.balls, balls_per_over),
        "balls": b.balls, "runs_conceded": b.runs_conceded, "wickets": b.wickets,
        "maidens": b.maidens, "dots": b.dots, "wides": b.wides, "noballs": b.noballs,
        "fours_conceded": b.fours_conceded, "sixes_conceded": b.sixes_conceded,
        "economy": economy_rate(b.runs_conceded, b.balls),
    } for b in bowl_rows]
    partnerships = [{
        "wicket": p.wicket_number, "batter1": names.get(p.batter1_id, "Unknown"),
        "batter2": names.get(p.batter2_id, "Unknown"), "runs": p.runs, "balls": p.balls,
        "unbroken": bool(p.unbroken),
    } for p in part_rows]
    return {
        "batting": batting, "bowling": bowling, "fall_of_wickets": [], "partnerships": partnerships,
        "total_runs": total_runs, "total_wickets": total_wickets, "legal_balls": legal_balls,
        "overs": balls_to_overs(legal_balls, balls_per_over), "extras": extras or {},
        "run_rate": round(total_runs / (legal_balls / balls_per_over), 2) if legal_balls else None,
    }


def get_match(db: Session, match_id: int, include_deliveries: bool = False) -> dict[str, Any]:
    m = db.get(Match, match_id)
    if m is None:
        raise NotFoundError("match", match_id)
    team_ids = {m.team1_id, m.team2_id}
    teams = _team_name_maps(db, team_ids)
    team_countries = _team_country_map(db, team_ids)
    comp = db.get(Competition, m.competition_id) if m.competition_id else None
    venue = db.get(Venue, m.venue_id) if m.venue_id else None
    source = db.get(DataSource, m.source_id)
    innings_rows = db.query(Innings).filter(Innings.match_id == m.id).order_by(Innings.innings_number).all()
    all_deliveries = db.query(Delivery).filter(Delivery.match_id == m.id).order_by(Delivery.innings_id, Delivery.over_number, Delivery.ball_in_over).all()
    player_ids = {d.batter_id for d in all_deliveries} | {d.non_striker_id for d in all_deliveries} | {d.bowler_id for d in all_deliveries}
    batting_rows = db.query(BattingInnings).filter(BattingInnings.match_id == m.id).order_by(
        BattingInnings.innings_id, BattingInnings.position, BattingInnings.id).all()
    bowling_rows = db.query(BowlingInnings).filter(BowlingInnings.match_id == m.id).order_by(
        BowlingInnings.innings_id, BowlingInnings.id).all()
    partnership_rows = db.query(Partnership).filter(Partnership.match_id == m.id).order_by(
        Partnership.innings_id, Partnership.wicket_number, Partnership.id).all()
    for b in batting_rows:
        player_ids |= {b.player_id}
        if b.bowler_id:
            player_ids.add(b.bowler_id)
        player_ids |= set(b.fielder_ids or [])
    player_ids |= {b.player_id for b in bowling_rows}
    for p in partnership_rows:
        player_ids |= {p.batter1_id, p.batter2_id}
    bat_by_innings: dict[int, list[BattingInnings]] = {}
    bowl_by_innings: dict[int, list[BowlingInnings]] = {}
    part_by_innings: dict[int, list[Partnership]] = {}
    for b in batting_rows:
        bat_by_innings.setdefault(b.innings_id, []).append(b)
    for b in bowling_rows:
        bowl_by_innings.setdefault(b.innings_id, []).append(b)
    for p in partnership_rows:
        part_by_innings.setdefault(p.innings_id, []).append(p)
    from app.models import Wicket
    wicket_rows = db.query(Wicket).filter(Wicket.match_id == m.id).order_by(Wicket.innings_id, Wicket.over_number, Wicket.ball_in_over).all()
    player_ids |= {w.player_out_id for w in wicket_rows} | {w.bowler_id for w in wicket_rows if w.bowler_id}
    for w in wicket_rows:
        player_ids |= set(w.fielder_ids or [])
    pom_players = db.query(Player).filter(Player.id.in_(m.player_of_match_ids or [])).all() if m.player_of_match_ids else []
    player_ids |= {p.id for p in pom_players}
    names = player_names(db, player_ids) if player_ids else {}

    deliv_by_innings: dict[int, list[dict[str, Any]]] = {}
    wkt_by_innings: dict[int, list[Wicket]] = {}
    for w in wicket_rows:
        wkt_by_innings.setdefault(w.innings_id, []).append(w)
    for d in all_deliveries:
        deliv_by_innings.setdefault(d.innings_id, []).append(d)

    innings_payload: list[dict[str, Any]] = []
    charts_innings: list[dict[str, Any]] = []
    match_sixes = match_fours = match_extras = 0
    for inn in innings_rows:
        d_rows = deliv_by_innings.get(inn.id, [])
        w_map: dict[tuple[int, int], list[dict[str, Any]]] = {}
        for w in wkt_by_innings.get(inn.id, []):
            w_map.setdefault((w.over_number, w.ball_in_over), []).append({
                "player_out": names.get(w.player_out_id, "Unknown"),
                "kind": w.kind,
                "fielder_names": [names.get(fid, "Unknown") for fid in (w.fielder_ids or [])],
            })
        deliveries = []
        for d in d_rows:
            deliveries.append({
                "over_number": d.over_number, "ball_in_over": d.ball_in_over,
                "batter": names.get(d.batter_id, "Unknown"), "non_striker": names.get(d.non_striker_id, "Unknown"),
                "bowler": names.get(d.bowler_id, "Unknown"),
                "batter_runs": d.batter_runs, "extra_runs": d.extra_runs, "total_runs": d.total_runs,
                "extras": d.extras or {},
                "wickets": w_map.get((d.over_number, d.ball_in_over), []),
            })
        if deliveries:
            card = analyze_innings(deliveries, m.balls_per_over)
            over_runs: dict[int, int] = {}
            for d in d_rows:
                over_runs[d.over_number] = over_runs.get(d.over_number, 0) + int(d.total_runs or 0)
            if over_runs:
                max_over = max(over_runs)
                series = []
                cumulative = 0
                for ov in range(0, max_over + 1):
                    r = over_runs.get(ov, 0)
                    cumulative += r
                    series.append({"over": ov + 1, "runs": r, "cumulative": cumulative})
                charts_innings.append({
                    "innings_number": inn.innings_number,
                    "batting_team": teams.get(inn.batting_team_id, "Unknown"),
                    "is_super_over": inn.is_super_over,
                    "overs": series,
                })
        elif bat_by_innings.get(inn.id) or bowl_by_innings.get(inn.id):
            card = _scorecard_from_rows(
                bat_by_innings.get(inn.id, []), bowl_by_innings.get(inn.id, []),
                part_by_innings.get(inn.id, []), names, inn.total_runs or 0, inn.total_wickets or 0,
                inn.legal_balls or 0, dict(inn.extras or {}), m.balls_per_over or 6)
        else:
            card = {
                "batting": [], "bowling": [], "fall_of_wickets": [], "partnerships": [],
                "total_runs": inn.total_runs or 0, "total_wickets": inn.total_wickets or 0,
                "legal_balls": inn.legal_balls or 0,
                "overs": balls_to_overs(inn.legal_balls or 0, m.balls_per_over or 6),
                "extras": dict(inn.extras or {}), "run_rate": None,
            }
        penalty_total = (inn.penalty_runs_pre or 0) + (inn.penalty_runs_post or 0)
        total_runs = card["total_runs"] + penalty_total
        match_sixes += sum(b["sixes"] for b in card["batting"])
        match_fours += sum(b["fours"] for b in card["batting"])
        card_extras = card["extras"] or {}
        match_extras += int(card_extras.get("total", sum(card_extras.values())) or 0) if "total" in card_extras else sum(card_extras.values())
        innings_payload.append({
            "innings_number": inn.innings_number,
            "batting_team": {"id": inn.batting_team_id, "name": teams.get(inn.batting_team_id, "Unknown")},
            "bowling_team": {"id": inn.bowling_team_id, "name": teams.get(inn.bowling_team_id, "Unknown")},
            "is_super_over": inn.is_super_over,
            "declared": inn.declared,
            "forfeited": inn.forfeited,
            "target": inn.target,
            "total_runs": total_runs,
            "total_wickets": card["total_wickets"],
            "legal_balls": card["legal_balls"],
            "overs": card["overs"],
            "run_rate": round(total_runs / (card["legal_balls"] / m.balls_per_over), 2) if card["legal_balls"] else None,
            "extras": card["extras"],
            "penalty_runs": {"pre": inn.penalty_runs_pre or 0, "post": inn.penalty_runs_post or 0},
            "batting": card["batting"],
            "bowling": card["bowling"],
            "did_not_bat": [],
            "fall_of_wickets": card["fall_of_wickets"],
            "partnerships": card["partnerships"],
            "has_ball_by_ball": bool(deliveries),
        })

    result = {
        "id": m.id,
        "source_match_id": m.source_match_id,
        "match_date": m.match_date.isoformat(),
        "dates": m.dates,
        "match_type": m.match_type,
        "match_type_number": m.match_type_number,
        "gender": m.gender,
        "team_type": m.team_type,
        "season": m.season,
        "competition": {"id": comp.id, "name": comp.name} if comp else None,
        "event_name": m.event_name,
        "event_match_number": m.event_match_number,
        "event_stage": m.event_stage,
        "venue": {"id": venue.id, "name": venue.name, "city": venue.city} if venue else ({"id": None, "name": m.venue_raw or None, "city": m.city or None}),
        "teams": [
            {"id": m.team1_id, "name": teams.get(m.team1_id, "Unknown"), "country": team_countries.get(m.team1_id)},
            {"id": m.team2_id, "name": teams.get(m.team2_id, "Unknown"), "country": team_countries.get(m.team2_id)},
        ],
        "overs_limit": m.overs_limit,
        "balls_per_over": m.balls_per_over,
        "toss": {
            "winner_team_id": m.toss_winner_team_id,
            "winner": teams.get(m.toss_winner_team_id) if m.toss_winner_team_id else None,
            "decision": m.toss_decision,
            "uncontested": m.toss_uncontested,
        },
        "outcome": {
            "result": m.outcome_result,
            "winner_team_id": m.winner_team_id,
            "winner": teams.get(m.winner_team_id) if m.winner_team_id else None,
            "by_runs": m.outcome_by_runs,
            "by_wickets": m.outcome_by_wickets,
            "by_innings": m.outcome_by_innings,
            "method": m.outcome_method,
            "text": m.outcome_text,
        },
        "player_of_match": [{"id": p.id, "name": p.name} for p in pom_players],
        "officials": m.officials or {},
        "innings": innings_payload,
        "match_statistics": {
            "fours": match_fours, "sixes": match_sixes, "extras": match_extras,
            "innings_totals": [
                {"innings_number": i["innings_number"], "team": i["batting_team"]["name"],
                 "runs": i["total_runs"], "wickets": i["total_wickets"], "overs": i["overs"]}
                for i in innings_payload
            ],
        },
        "data": {
            "has_ball_by_ball": m.has_ball_by_ball,
            "data_completeness": m.data_completeness,
            "verification_status": m.verification_status,
            "source": {
                "slug": source.slug if source else None,
                "name": source.name if source else None,
                "url": source.official_url if source else None,
                "license": source.license_name if source else None,
                "license_url": source.license_url if source else None,
                "attribution": source.attribution_text if source else None,
            },
            "source_url": m.source_url,
            "source_match_id": m.source_match_id,
            "imported_at": m.imported_at.isoformat() if m.imported_at else None,
            "limitations": (
                "Ball-by-ball data as published by the source. No shot-location or pitch coordinates are available, so wagon-wheel and pitch maps are not shown."
                if m.has_ball_by_ball else
                "Scorecard only. Ball-by-ball data is not available for this match. Batting and bowling figures come from the historical scorecard; some old scorecards do not list the bowler or fielders for a dismissal, balls faced are missing on some cards (so strike rates can be overstated), and extras are not broken down by type."
            ),
        },
        "record_type": "OFFICIAL",
        "charts": {
            "innings": charts_innings,
            "note": "Manhattan (runs per over) and worm (cumulative runs) are calculated from stored ball-by-ball deliveries. Wagon-wheel and pitch maps need shot coordinates, which the source does not provide, so they are not shown.",
        },
    }
    if include_deliveries:
        timeline = []
        for inn in innings_payload:
            inn_row = next((r for r in innings_rows if r.innings_number == inn["innings_number"]), None)
            if inn_row is None:
                continue
            for d in deliv_by_innings.get(inn_row.id, []):
                timeline.append({
                    "innings_number": inn["innings_number"], "over": d.over_number,
                    "ball": d.ball_in_over, "batter": names.get(d.batter_id), "bowler": names.get(d.bowler_id),
                    "non_striker": names.get(d.non_striker_id),
                    "runs": d.total_runs, "batter_runs": d.batter_runs,
                    "extras": {k: v for k, v in (d.extras or {}).items() if v},
                    "is_legal": d.is_legal,
                    "wickets": [
                        {"player_out": names.get(w.player_out_id), "kind": w.kind,
                         "fielders": [names.get(fid) for fid in (w.fielder_ids or [])]}
                        for w in wkt_by_innings.get(inn_row.id, [])
                        if w.over_number == d.over_number and w.ball_in_over == d.ball_in_over
                    ],
                })
        result["deliveries"] = timeline
    return result


def _innings_id_for(innings_rows: list[Innings], innings_number: int) -> int:
    for i in innings_rows:
        if i.innings_number == innings_number:
            return i.id
    return -1


def get_match_by_source_id(db: Session, source_match_id: str) -> dict[str, Any]:
    m = db.query(Match).filter(Match.source_match_id == source_match_id).first()
    if m is None:
        raise NotFoundError("match", source_match_id)
    return get_match(db, m.id)
