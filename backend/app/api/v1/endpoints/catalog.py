"""Read API: matches, players, teams, competitions, venues, statistics, records,
search, coverage and data sources."""
from __future__ import annotations

from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Depends, Path, Query, Response
from sqlalchemy.orm import Session

from app.core.cache import cached_call
from app.core.db import get_db
from app.core.errors import BadRequestError, NotFoundError
from sqlalchemy import func, select

from app.models import Competition, Player, Team, Venue, Match, DataSource
from app.services import competitions as comp_svc
from app.services import analysis as analysis_svc
from app.services import coverage_service as cov_svc
from app.services import matches as match_svc
from app.services import players as player_svc
from app.services import records_service
from app.services import search as search_svc
from app.services import teams as team_svc
from app.services import venues as venue_svc
from app.services.intelligence import match_insights, player_insights
from app.services.stats_queries import (
    RATE_METRIC_MIN_INNINGS,
    StatsFilters,
    batting_leaders,
    bowling_leaders,
    phase_batting_leaders,
    phase_bowling_leaders,
    matchup,
    phase_supported_formats,
)

router = APIRouter()


def _cached(prefix: str, args: tuple, kwargs: dict, fn):
    value, hit = cached_call(prefix, args, kwargs, fn)
    return value, "HIT" if hit else "MISS"


# --------------------------------------------------------------------------
# Health
# --------------------------------------------------------------------------
@router.get("/health", tags=["Health"])
def health(db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        matches = db.query(func.count(Match.id)).scalar() or 0
        players = db.query(func.count(Player.id)).scalar() or 0
        sources = db.query(func.count(DataSource.id)).scalar() or 0
        db_ok = True
    except Exception:
        matches = players = sources = 0
        db_ok = False
    return {"status": "ok" if db_ok else "degraded", "database": "connected" if db_ok else "error",
            "counts": {"matches": matches, "players": players, "sources": sources}}


# --------------------------------------------------------------------------
# Matches
# --------------------------------------------------------------------------
@router.get("/matches", tags=["Matches"])
def list_matches(
    response: Response,
    format: str | None = Query(None, description="Match type code, e.g. Test, ODI, T20, IT20"),
    gender: str | None = None,
    team_id: int | None = None,
    competition_id: int | None = None,
    season: str | None = None,
    venue_id: int | None = None,
    country: str | None = Query(None, description="Host country of the match, e.g. India"),
    date_from: date | None = None,
    date_to: date | None = None,
    category: str | None = Query(None, description="Match category: international, league, domestic, or a comma list e.g. international,league"),
    team_type: str | None = None,
    has_result: bool | None = None,
    sort: Literal["date_desc", "date_asc"] = "date_desc",
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    kwargs = dict(format=format, gender=gender, team_id=team_id, competition_id=competition_id, season=season,
                  venue_id=venue_id, country=country, category=category, date_from=date_from, date_to=date_to,
                  team_type=team_type, has_result=has_result, sort=sort, page=page, page_size=page_size)
    if page > 50 or any(v is not None for v in (team_id, competition_id, venue_id, date_from, date_to, season)):
        data = match_svc.list_matches(db, **kwargs)
        response.headers["X-Cache"] = "BYPASS"
        return data
    data, cache_state = _cached("matches", (), kwargs, lambda: match_svc.list_matches(db, **kwargs))
    response.headers["X-Cache"] = cache_state
    return data


@router.get("/matches/options", tags=["Matches"])
def matches_options(response: Response, db: Session = Depends(get_db)) -> dict[str, Any]:
    data, cache_state = _cached("matches_options", (), {}, lambda: match_svc.match_options(db))
    response.headers["X-Cache"] = cache_state
    return data


@router.get("/matches/{match_id}", tags=["Matches"])
def get_match(match_id: int = Path(..., ge=1), include_deliveries: bool = False, response: Response = None,
              db: Session = Depends(get_db)) -> dict[str, Any]:
    data, cache_state = _cached("match", (match_id,), {"include_deliveries": include_deliveries},
                                lambda: match_svc.get_match(db, match_id, include_deliveries=include_deliveries))
    if response is not None:
        response.headers["X-Cache"] = cache_state
    return data


@router.get("/matches/{match_id}/insights", tags=["Intelligence"])
def get_match_insights(match_id: int = Path(..., ge=1), db: Session = Depends(get_db)) -> dict[str, Any]:
    return match_insights(db, match_id)


# --------------------------------------------------------------------------
# Players
# --------------------------------------------------------------------------
@router.get("/players", tags=["Players"])
def list_players(
    q: str | None = None, format: str | None = None, gender: str | None = None,
    page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return player_svc.list_players(db, q=q, format=format, gender=gender, page=page, page_size=page_size)


@router.get("/players/compare", tags=["Players"])
def compare_players(
    player_ids: str = Query(..., description="Comma-separated player ids, e.g. 1,2"),
    format: str | None = None, gender: str | None = None, competition_id: int | None = None,
    season: str | None = None, venue_id: int | None = None, date_from: date | None = None, date_to: date | None = None,
    match_category: Literal["international", "league", "domestic"] | None = Query(
        None, description="Match category: international, league or domestic. Leave empty to combine all."),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        ids = [int(x) for x in player_ids.split(",") if x.strip()]
    except ValueError:
        raise BadRequestError("player_ids must be a comma-separated list of integers")
    f = StatsFilters(format=format, gender=gender, competition_id=competition_id, season=season, venue_id=venue_id,
                     date_from=date_from, date_to=date_to, category=match_category)
    return player_svc.compare_players(db, ids, f)


@router.get("/players/{player_id}", tags=["Players"])
def get_player(player_id: int = Path(..., ge=1), response: Response = None, db: Session = Depends(get_db)) -> dict[str, Any]:
    data, cache_state = _cached("player", (player_id,), {}, lambda: player_svc.player_profile(db, player_id))
    if response is not None:
        response.headers["X-Cache"] = cache_state
    return data


@router.get("/players/{player_id}/timeline", tags=["Players"])
def get_player_timeline(player_id: int = Path(..., ge=1), format: str | None = None,
                        limit: int = Query(60, ge=1, le=200), db: Session = Depends(get_db)) -> dict[str, Any]:
    return analysis_svc.player_timeline(db, player_id, format=format, limit=limit)


@router.get("/players/{player_id}/stats", tags=["Players", "Statistics"])
def get_player_stats(
    player_id: int = Path(..., ge=1), response: Response = None,
    format: str | None = None, gender: str | None = None, competition_id: int | None = None,
    season: str | None = None, venue_id: int | None = None, opponent_id: int | None = None,
    team_id: int | None = None, date_from: date | None = None, date_to: date | None = None,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    f = StatsFilters(format=format, gender=gender, competition_id=competition_id, season=season, venue_id=venue_id,
                     opponent_id=opponent_id, team_id=team_id, date_from=date_from, date_to=date_to)
    kwargs = {"format": format, "gender": gender, "competition_id": competition_id, "season": season,
              "venue_id": venue_id, "opponent_id": opponent_id, "team_id": team_id,
              "date_from": date_from, "date_to": date_to}
    data, cache_state = _cached("player_stats", (player_id,), kwargs, lambda: player_svc.player_stats(db, player_id, f))
    if response is not None:
        response.headers["X-Cache"] = cache_state
    return data


@router.get("/players/{player_id}/insights", tags=["Players", "Intelligence"])
def get_player_insights(player_id: int = Path(..., ge=1), format: str | None = None, db: Session = Depends(get_db)) -> dict[str, Any]:
    return player_insights(db, player_id, format=format)


# --------------------------------------------------------------------------
# Teams
# --------------------------------------------------------------------------
@router.get("/teams", tags=["Teams"])
def list_teams(q: str | None = None, team_type: str | None = None,
               page: int = Query(1, ge=1), page_size: int = Query(30, ge=1, le=100),
               db: Session = Depends(get_db)) -> dict[str, Any]:
    return team_svc.list_teams(db, q=q, page=page, page_size=page_size, team_type=team_type)


@router.get("/teams/{team_id}", tags=["Teams"])
def get_team(team_id: int = Path(..., ge=1), format: str | None = None, db: Session = Depends(get_db)) -> dict[str, Any]:
    return team_svc.get_team(db, team_id, format=format)


@router.get("/teams/{team_id}/squad", tags=["Teams"])
def get_team_squad(team_id: int = Path(..., ge=1), competition_id: int | None = None,
                   format: str | None = None, db: Session = Depends(get_db)) -> dict[str, Any]:
    return analysis_svc.team_squad(db, team_id, competition_id=competition_id, format=format)


@router.get("/teams/{team_id}/venue-record", tags=["Teams"])
def get_team_venue_record(team_id: int = Path(..., ge=1), venue_id: int = Query(..., ge=1), db: Session = Depends(get_db)) -> dict[str, Any]:
    return team_svc.team_venue_record(db, team_id, venue_id)


# --------------------------------------------------------------------------
# Competitions
# --------------------------------------------------------------------------
@router.get("/competitions", tags=["Competitions"])
def list_competitions(q: str | None = None, gender: str | None = None,
                      page: int = Query(1, ge=1), page_size: int = Query(30, ge=1, le=100),
                      db: Session = Depends(get_db)) -> dict[str, Any]:
    return comp_svc.list_competitions(db, q=q, gender=gender, page=page, page_size=page_size)


@router.get("/competitions/{competition_id}", tags=["Competitions"])
def get_competition(competition_id: int = Path(..., ge=1), db: Session = Depends(get_db)) -> dict[str, Any]:
    return comp_svc.get_competition(db, competition_id)


@router.get("/competitions/{competition_id}/seasons/{season}/standings", tags=["Competitions"])
def get_standings(competition_id: int = Path(..., ge=1), season: str = Path(...), db: Session = Depends(get_db)) -> dict[str, Any]:
    return comp_svc.standings(db, competition_id, season)


@router.get("/competitions/{competition_id}/leaders", tags=["Competitions", "Statistics"])
def get_competition_leaders(competition_id: int = Path(..., ge=1), season: str | None = None,
                            kind: Literal["batting", "bowling"] = "batting", metric: str = "runs",
                            limit: int = Query(20, ge=1, le=100), min_balls: int | None = Query(None, ge=0),
                            db: Session = Depends(get_db)) -> dict[str, Any]:
    return comp_svc.competition_leaders(db, competition_id, season, kind, metric, limit=limit, min_balls=min_balls)


# --------------------------------------------------------------------------
# Venues
# --------------------------------------------------------------------------
@router.get("/venues", tags=["Venues"])
def list_venues(q: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(30, ge=1, le=100),
                db: Session = Depends(get_db)) -> dict[str, Any]:
    return venue_svc.list_venues(db, q=q, page=page, page_size=page_size)


@router.get("/venues/{venue_id}", tags=["Venues"])
def get_venue(venue_id: int = Path(..., ge=1), db: Session = Depends(get_db)) -> dict[str, Any]:
    return venue_svc.get_venue(db, venue_id)


# --------------------------------------------------------------------------
# Statistics lab
# --------------------------------------------------------------------------
@router.get("/statistics/filters", tags=["Statistics"])
def statistics_filters(db: Session = Depends(get_db)) -> dict[str, Any]:
    formats = [r[0] for r in db.query(Match.match_type).distinct().order_by(Match.match_type).all()]
    genders = [r[0] for r in db.query(Match.gender).distinct().order_by(Match.gender).all()]
    comps = db.query(Competition.id, Competition.name, Competition.gender).order_by(Competition.name).all()
    return {
        "formats": formats, "genders": genders,
        "phase_formats": phase_supported_formats(),
        "phases": ["powerplay", "middle", "death"],
        "competitions": [{"id": c.id, "name": c.name, "gender": c.gender} for c in comps],
        "batting_metrics": ["runs", "average", "strike_rate", "high_score", "hundreds", "fifties", "sixes", "fours"],
        "bowling_metrics": ["wickets", "economy", "average", "strike_rate", "maidens", "dots"],
        "phase_batting_metrics": ["runs", "strike_rate", "sixes", "boundaries"],
        "phase_bowling_metrics": ["wickets", "economy", "average", "strike_rate", "dots"],
    }


@router.get("/statistics/leaders", tags=["Statistics"])
def statistics_leaders(
    response: Response,
    category: Literal["batting", "bowling"] = "batting",
    metric: str = "runs",
    format: str | None = None, gender: str | None = None, competition_id: int | None = None,
    season: str | None = None, venue_id: int | None = None,
    phase: Literal["powerplay", "middle", "death"] | None = None,
    match_category: Literal["international", "league", "domestic"] | None = Query(
        None, description="Match category: international, league or domestic. Leave empty to combine all."),
    limit: int = Query(20, ge=1, le=100),
    min_balls: int | None = Query(None, ge=0),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    f = StatsFilters(format=format, gender=gender, competition_id=competition_id, season=season, venue_id=venue_id,
                     category=match_category)
    kwargs = dict(category=category, metric=metric, format=format, gender=gender, competition_id=competition_id,
                  season=season, venue_id=venue_id, phase=phase, match_category=match_category,
                  limit=limit, min_balls=min_balls)

    def run():
        if phase:
            try:
                items = (phase_bowling_leaders(db, f, phase, metric, limit=limit, min_balls=min_balls or 30)
                         if category == "bowling" else
                         phase_batting_leaders(db, f, phase, metric, limit=limit, min_balls=min_balls or 30))
            except ValueError as exc:
                raise BadRequestError(str(exc))
            return {"category": category, "metric": metric, "phase": phase, "format": format,
                    "match_category": match_category, "filters": kwargs, "items": items,
                    "note": "Phase figures are calculated from ball-by-ball deliveries in overs 1-6/7-15/16-20 (T20) or 1-10/11-40/41-50 (ODI)."}
        try:
            items = (batting_leaders(db, f, metric, limit=limit, min_balls=min_balls) if category == "batting"
                     else bowling_leaders(db, f, metric, limit=limit, min_balls=min_balls))
        except ValueError as exc:
            raise BadRequestError(str(exc))
        note = "Aggregated from stored innings. Minimum balls filters apply only when supplied."
        if metric in ("average", "strike_rate") and min_balls is None:
            note = (f"Aggregated from stored innings. {metric.replace('_', ' ').capitalize()} lists need at least "
                    f"{RATE_METRIC_MIN_INNINGS} innings.")
        return {"category": category, "metric": metric, "match_category": match_category,
                "filters": kwargs, "items": items, "note": note}

    data, cache_state = _cached("leaders", (), kwargs, run)
    response.headers["X-Cache"] = cache_state
    return data


@router.get("/statistics/partnerships", tags=["Statistics"])
def statistics_partnerships(
    format: str | None = None, gender: str | None = None, competition_id: int | None = None,
    season: str | None = None, venue_id: int | None = None, team_id: int | None = None,
    category: Literal["international", "league", "domestic"] | None = Query(None),
    date_from: date | None = None, date_to: date | None = None,
    limit: int = Query(20, ge=1, le=100), db: Session = Depends(get_db),
) -> dict[str, Any]:
    f = StatsFilters(format=format, gender=gender, competition_id=competition_id, season=season,
                     venue_id=venue_id, team_id=team_id, category=category, date_from=date_from, date_to=date_to)
    return analysis_svc.partnership_leaders(db, f, limit=limit)


@router.get("/statistics/fall-of-wickets", tags=["Statistics"])
def statistics_fall_of_wickets(
    format: str | None = None, gender: str | None = None, competition_id: int | None = None,
    season: str | None = None, venue_id: int | None = None, team_id: int | None = None,
    category: Literal["international", "league", "domestic"] | None = Query(None),
    date_from: date | None = None, date_to: date | None = None,
    limit: int = Query(10, ge=1, le=50), db: Session = Depends(get_db),
) -> dict[str, Any]:
    f = StatsFilters(format=format, gender=gender, competition_id=competition_id, season=season,
                     venue_id=venue_id, team_id=team_id, category=category, date_from=date_from, date_to=date_to)
    return analysis_svc.fall_of_wickets(db, f, limit=limit)


@router.get("/statistics/chase", tags=["Statistics"])
def statistics_chase_defend(
    format: str | None = None, gender: str | None = None, competition_id: int | None = None,
    season: str | None = None, venue_id: int | None = None, team_id: int | None = None,
    category: Literal["international", "league", "domestic"] | None = Query(None),
    date_from: date | None = None, date_to: date | None = None, db: Session = Depends(get_db),
) -> dict[str, Any]:
    f = StatsFilters(format=format, gender=gender, competition_id=competition_id, season=season,
                     venue_id=venue_id, team_id=team_id, category=category, date_from=date_from, date_to=date_to)
    return analysis_svc.chase_defend(db, f)


@router.get("/statistics/run-rate", tags=["Statistics"])
def statistics_run_rate_by_over(
    format: str | None = None, gender: str | None = None, competition_id: int | None = None,
    season: str | None = None, venue_id: int | None = None, team_id: int | None = None,
    category: Literal["international", "league", "domestic"] | None = Query(None),
    date_from: date | None = None, date_to: date | None = None,
    max_overs: int = Query(20, ge=1, le=50), db: Session = Depends(get_db),
) -> dict[str, Any]:
    f = StatsFilters(format=format, gender=gender, competition_id=competition_id, season=season,
                     venue_id=venue_id, team_id=team_id, category=category, date_from=date_from, date_to=date_to)
    return analysis_svc.run_rate_by_over(db, f, max_overs=max_overs)


@router.get("/statistics/trends", tags=["Statistics"])
def statistics_trends(
    format: str | None = None, gender: str | None = None, competition_id: int | None = None,
    venue_id: int | None = None, team_id: int | None = None,
    category: Literal["international", "league", "domestic"] | None = Query(None),
    date_from: date | None = None, date_to: date | None = None,
    limit: int = Query(24, ge=1, le=60), db: Session = Depends(get_db),
) -> dict[str, Any]:
    f = StatsFilters(format=format, gender=gender, competition_id=competition_id,
                     venue_id=venue_id, team_id=team_id, category=category, date_from=date_from, date_to=date_to)
    return analysis_svc.season_trends(db, f, limit=limit)


@router.get("/statistics/matchups", tags=["Statistics"])
def statistics_matchup(batter_id: int = Query(..., ge=1), bowler_id: int = Query(..., ge=1),
                       format: str | None = None, db: Session = Depends(get_db)) -> dict[str, Any]:
    for pid, label in ((batter_id, "batter"), (bowler_id, "bowler")):
        if db.get(Player, pid) is None:
            raise NotFoundError(label, pid)
    return matchup(db, batter_id, bowler_id, format=format)


# --------------------------------------------------------------------------
# Records
# --------------------------------------------------------------------------
@router.get("/records", tags=["Records"])
def records(response: Response, format: str | None = None, gender: str | None = None,
            competition_id: int | None = None, season: str | None = None,
            category: Literal["international", "league", "domestic"] | None = Query(
                None, description="Match category: international, league or domestic. Leave empty to combine all."),
            date_from: date | None = None, date_to: date | None = None,
            limit: int = Query(10, ge=1, le=50), db: Session = Depends(get_db)) -> dict[str, Any]:
    f = StatsFilters(format=format, gender=gender, competition_id=competition_id, season=season,
                     date_from=date_from, date_to=date_to, category=category)
    kwargs = {"format": format, "gender": gender, "competition_id": competition_id, "season": season,
              "category": category, "date_from": date_from, "date_to": date_to, "limit": limit}
    data, cache_state = _cached("records", (), kwargs, lambda: records_service.records_overview(db, f, limit=limit))
    response.headers["X-Cache"] = cache_state
    return data


@router.get("/records/eras", tags=["Records"])
def record_eras(response: Response, format: str | None = None, gender: str | None = None,
                category: Literal["international", "league", "domestic"] | None = Query(
                    None, description="Match category: international, league or domestic. Leave empty to combine all."),
                db: Session = Depends(get_db)) -> dict[str, Any]:
    f = StatsFilters(format=format, gender=gender, category=category)
    kwargs = {"format": format, "gender": gender, "category": category}
    data, cache_state = _cached("record_eras", (), kwargs, lambda: {"eras": records_service.available_eras(db, f)})
    response.headers["X-Cache"] = cache_state
    return data


@router.get("/records/{topic}", tags=["Records"])
def record_topic(topic: str, format: str | None = None, gender: str | None = None,
                 competition_id: int | None = None, season: str | None = None,
                 category: Literal["international", "league", "domestic"] | None = Query(
                     None, description="Match category: international, league or domestic. Leave empty to combine all."),
                 date_from: date | None = None, date_to: date | None = None,
                 limit: int = Query(10, ge=1, le=100), db: Session = Depends(get_db)) -> dict[str, Any]:
    f = StatsFilters(format=format, gender=gender, competition_id=competition_id, season=season,
                     date_from=date_from, date_to=date_to, category=category)
    topics = {
        "most_runs": lambda: batting_leaders(db, f, "runs", limit=limit),
        "most_wickets": lambda: bowling_leaders(db, f, "wickets", limit=limit),
        "highest_scores": lambda: records_service.highest_scores(db, f, limit=limit),
        "best_bowling": lambda: records_service.best_bowling_innings(db, f, limit=limit),
        "most_sixes": lambda: batting_leaders(db, f, "sixes", limit=limit),
        "most_fours": lambda: batting_leaders(db, f, "fours", limit=limit),
        "most_hundreds": lambda: batting_leaders(db, f, "hundreds", limit=limit),
        "most_fifties": lambda: batting_leaders(db, f, "fifties", limit=limit),
        "most_ducks": lambda: batting_leaders(db, f, "ducks", limit=limit),
        "most_catches": lambda: records_service.fielding_records(db, f, limit=limit)["most_catches"],
        "most_stumpings": lambda: records_service.fielding_records(db, f, limit=limit)["most_stumpings"],
        "most_player_of_match": lambda: records_service.most_player_of_match(db, f, limit=limit),
        "highest_team_totals": lambda: records_service.highest_team_totals(db, f, limit=limit),
        "biggest_wins_runs": lambda: records_service.biggest_wins(db, f, "runs", limit=limit),
        "biggest_wins_wickets": lambda: records_service.biggest_wins(db, f, "wickets", limit=limit),
    }
    if topic not in topics:
        raise NotFoundError("record topic", topic)
    return {"topic": topic, "filters": {k: v for k, v in f.__dict__.items() if v is not None}, "items": topics[topic](),
            "note": "Computed from stored matches only. Check innings counts where relevant."}


# --------------------------------------------------------------------------
# Search
# --------------------------------------------------------------------------
@router.get("/search", tags=["Search"])
def search(q: str = Query(..., min_length=1, max_length=100), limit: int = Query(5, ge=1, le=20),
           db: Session = Depends(get_db)) -> dict[str, Any]:
    return search_svc.unified_search(db, q, limit=limit)


# --------------------------------------------------------------------------
# Coverage
# --------------------------------------------------------------------------
@router.get("/coverage", tags=["Coverage"])
def coverage(response: Response, db: Session = Depends(get_db)) -> dict[str, Any]:
    data, cache_state = _cached("coverage", (), {}, lambda: cov_svc.coverage_overview(db))
    response.headers["X-Cache"] = cache_state
    return data


@router.get("/coverage/summary", tags=["Coverage"])
def coverage_summary(db: Session = Depends(get_db)) -> dict[str, Any]:
    snaps = cov_svc.latest_snapshots(db)
    return {
        "overall": next((s for s in snaps if s["scope_type"] == "OVERALL"), None),
        "formats": [{"format": s["scope_key"], "total_matches": s["total_matches"],
                     "latest_match_date": s["latest_match_date"], "coverage_status": s["coverage_status"],
                     "coverage_label": s["coverage_label"], "gap_count": s["gap_count"]}
                    for s in snaps if s["scope_type"] == "FORMAT"],
        "last_audit_at": next((s["last_audit_at"] for s in snaps if s["scope_type"] == "OVERALL"), None),
    }


@router.get("/coverage/freshness", tags=["Coverage"])
def coverage_freshness(format: str | None = None, competition_id: int | None = None, gender: str | None = None,
                       db: Session = Depends(get_db)) -> dict[str, Any]:
    return cov_svc.freshness(db, format=format, competition_id=competition_id, gender=gender)


@router.get("/coverage/gaps", tags=["Coverage"])
def coverage_gaps(gap_type: str | None = None, competition_id: int | None = None,
                  limit: int = Query(100, ge=1, le=500), db: Session = Depends(get_db)) -> dict[str, Any]:
    return cov_svc.list_gaps(db, gap_type=gap_type, competition_id=competition_id, limit=limit)


@router.get("/coverage/export", tags=["Coverage"])
def coverage_export(format: Literal["json", "csv"] = "json", db: Session = Depends(get_db)) -> Response:
    content, media_type = cov_svc.export_coverage(db, fmt=format)
    filename = "krikora_coverage.json" if format == "json" else "krikora_coverage.csv"
    return Response(content=content, media_type=media_type, headers={"Content-Disposition": f'attachment; filename="{filename}"'})


# --------------------------------------------------------------------------
# Data sources
# --------------------------------------------------------------------------
@router.get("/data-sources", tags=["Data sources"])
def list_data_sources(db: Session = Depends(get_db)) -> dict[str, Any]:
    items = cov_svc.list_sources(db)
    return {
        "items": items,
        "attribution": "Match data provided by Cricsheet (https://cricsheet.org), licensed under the Open Data Commons Attribution License 1.0.",
    }


@router.get("/data-sources/import-runs", tags=["Data sources"])
def list_import_runs(limit: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)) -> dict[str, Any]:
    return {"items": cov_svc.import_runs(db, limit=limit)}
