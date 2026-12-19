"""Expansion feature API: Player DNA, simulation, rivalries, records, detective,
anomalies, dream teams, knowledge, archaeology, venues, atlas, graph, daily and
prediction status.

Naming follows the existing API conventions (`/players/{id}/...`,
`/records/...`, `/venues/...`). All new read endpoints return a payload that
states its record type and coverage.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter, Body, Depends, Path, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.cache import cached_call
from app.core.db import get_db
from app.core.errors import BadRequestError, NotFoundError
from app.services import (
    anomaly_hunter, archaeology, atlas, daily, detective, dream_xi, graph_service,
    knowledge, player_dna, prediction_arena, records_advanced, rivalry, simulation,
    venue_universe,
)
from app.services import community as community_svc
from app.models import Match

router = APIRouter()


def _cached(prefix: str, args: tuple, kwargs: dict, fn):
    value, hit = cached_call(prefix, args, kwargs, fn)
    return value, "HIT" if hit else "MISS"


def _validate_format(db: Session, fmt: str | None) -> str | None:
    """A format filter must be one of the match types stored in the database."""
    if fmt is None or not str(fmt).strip():
        return None
    wanted = str(fmt).strip()
    allowed = {row[0] for row in db.query(Match.match_type).distinct().all() if row[0]}
    if wanted not in allowed:
        raise BadRequestError(
            f"Unknown format '{wanted}'. Stored match types: {', '.join(sorted(allowed)) or 'none'}."
        )
    return wanted


# --------------------------------------------------------------------------
# Player DNA
# --------------------------------------------------------------------------
@router.get("/players/{player_id}/dna", tags=["Player DNA"])
def get_player_dna(
    player_id: int = Path(..., ge=1),
    format: str | None = Query(None, description="Match type, e.g. T20, ODI, Test"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    fmt = _validate_format(db, format)
    value, _ = _cached("player_dna", (player_id, fmt), {}, lambda: player_dna.player_dna(db, player_id, fmt))
    return value


@router.get("/players/dna/compare", tags=["Player DNA"])
def compare_player_dna(
    player_ids: str = Query(..., description="Comma separated player ids (2-4)"),
    format: str | None = None,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ids = [int(p) for p in player_ids.split(",") if p.strip().isdigit()]
    fmt = _validate_format(db, format)
    value, _ = _cached("player_dna_compare", (tuple(ids), fmt), {},
                       lambda: player_dna.compare_dna(db, ids, fmt))
    return value


# --------------------------------------------------------------------------
# Simulation
# --------------------------------------------------------------------------
class ChaseIn(BaseModel):
    target: int = Field(..., ge=1, le=600)
    score: int = Field(..., ge=0, le=600)
    wickets_lost: int = Field(..., ge=0, le=10)
    overs_completed: float = Field(..., ge=0, le=50)
    overs_limit: int = Field(20, ge=1, le=50)
    format: str = Field("T20", max_length=20)
    trials: int = Field(5000, ge=500, le=20000)


class ScenarioIn(BaseModel):
    score: int = Field(..., ge=0, le=600)
    wickets_lost: int = Field(..., ge=0, le=10)
    overs_completed: float = Field(..., ge=0, le=50)
    overs_limit: int = Field(20, ge=1, le=50)
    format: str = Field("T20", max_length=20)
    trials: int = Field(3000, ge=500, le=20000)


class TournamentIn(BaseModel):
    teams: list[str] = Field(..., min_length=2, max_length=12)
    played: list[dict[str, Any]] = Field(default_factory=list, description='Rows like {"team":"A","points":4,"nrr":0.3}')
    remaining: list[dict[str, str]] = Field(default_factory=list, description='Fixtures like {"home":"A","away":"B"}')
    points_win: int = Field(2, ge=0, le=10)
    points_tie: int = Field(1, ge=0, le=10)
    qualify: int = Field(2, ge=1, le=12)
    trials: int = Field(2000, ge=200, le=20000)


class EraIn(BaseModel):
    players_a: list[int] = Field(..., min_length=1, max_length=20)
    players_b: list[int] = Field(..., min_length=1, max_length=20)
    label_a: str = "Selection A"
    label_b: str = "Selection B"


@router.post("/simulations/chase", tags=["Simulation"])
def simulate_chase(payload: ChaseIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    return simulation.chase_simulation(
        db, target=payload.target, score=payload.score, wickets_lost=payload.wickets_lost,
        overs_completed=payload.overs_completed, overs_limit=payload.overs_limit,
        fmt=payload.format, trials=payload.trials,
    )


@router.post("/simulations/match", tags=["Simulation"])
def simulate_match(payload: ScenarioIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    return simulation.match_scenario(
        db, score=payload.score, wickets_lost=payload.wickets_lost,
        overs_completed=payload.overs_completed, overs_limit=payload.overs_limit,
        fmt=payload.format, trials=payload.trials,
    )


@router.post("/simulations/tournament", tags=["Simulation"])
def simulate_tournament(payload: TournamentIn) -> dict[str, Any]:
    return simulation.tournament_simulation(
        teams=payload.teams, played=payload.played, remaining=payload.remaining,
        points_win=payload.points_win, points_tie=payload.points_tie,
        qualify=payload.qualify, trials=payload.trials,
    )


@router.post("/simulations/era", tags=["Simulation"])
def simulate_era(payload: EraIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    return simulation.era_comparison(db, player_ids_a=payload.players_a, player_ids_b=payload.players_b,
                                     label_a=payload.label_a, label_b=payload.label_b)


@router.get("/simulations/model", tags=["Simulation"])
def simulation_model(format: str = Query("T20"), db: Session = Depends(get_db)) -> dict[str, Any]:
    value, _ = _cached("sim_model", (format,), {}, lambda: {
        "format": format,
        "ball_model": simulation.ball_model(db, format),
        "chase_baseline": simulation.chase_baseline(db, format),
        "record_type": "HYPOTHETICAL_MODEL_INPUT",
    })
    return value


# --------------------------------------------------------------------------
# Rivalries
# --------------------------------------------------------------------------
@router.get("/rivalries/teams", tags=["Rivalries"])
def list_team_rivalries(format: str | None = None, limit: int = Query(20, ge=1, le=100),
                        db: Session = Depends(get_db)) -> dict[str, Any]:
    value, _ = _cached("rivalries_top", (format, limit), {}, lambda: rivalry.top_rivalries(db, format, limit))
    return value


@router.get("/rivalries/teams/{team_a_id}/{team_b_id}", tags=["Rivalries"])
def team_rivalry(team_a_id: int = Path(..., ge=1), team_b_id: int = Path(..., ge=1),
                 db: Session = Depends(get_db)) -> dict[str, Any]:
    value, _ = _cached("rivalry_teams", (team_a_id, team_b_id), {}, lambda: rivalry.head_to_head(db, team_a_id, team_b_id))
    return value


@router.get("/rivalries/players", tags=["Rivalries"])
def player_rivalry(batter_id: int = Query(..., ge=1), bowler_id: int = Query(..., ge=1),
                   format: str | None = None, db: Session = Depends(get_db)) -> dict[str, Any]:
    value, _ = _cached("rivalry_players", (batter_id, bowler_id, format), {},
                       lambda: rivalry.player_rivalry(db, batter_id, bowler_id, format))
    return value


# --------------------------------------------------------------------------
# Records
# --------------------------------------------------------------------------
@router.get("/records/progression", tags=["Records"])
def record_progression(
    category: str = Query(..., description="highest_individual_score, highest_team_total, most_hundreds, most_wickets, best_bowling"),
    format: str | None = None, gender: str | None = None,
    date_from: date | None = None, date_to: date | None = None,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    value, _ = _cached("rec_progression", (category, format, gender, date_from, date_to), {},
                       lambda: records_advanced.record_progression(db, category, format, gender, date_from, date_to))
    return value


@router.get("/records/rarity", tags=["Records"])
def record_rarity(event: str = Query(...), format: str | None = None, gender: str | None = None,
                  db: Session = Depends(get_db)) -> dict[str, Any]:
    value, _ = _cached("rec_rarity", (event, format, gender), {},
                       lambda: records_advanced.rarity(db, event, format, gender))
    return value


@router.get("/records/longest-standing", tags=["Records"])
def records_longest_standing(format: str | None = None, limit: int = Query(15, ge=1, le=50),
                             db: Session = Depends(get_db)) -> dict[str, Any]:
    value, _ = _cached("rec_longest", (format, limit), {}, lambda: records_advanced.longest_standing(db, format, limit))
    return value


@router.get("/records/watch", tags=["Records"])
def records_watch(format: str | None = None, limit: int = Query(20, ge=1, le=100),
                  db: Session = Depends(get_db)) -> dict[str, Any]:
    value, _ = _cached("rec_watch", (format, limit), {}, lambda: records_advanced.record_watch(db, format, limit))
    return value


@router.get("/records/options", tags=["Records"])
def records_options(db: Session = Depends(get_db)) -> dict[str, Any]:
    return {
        "progression_categories": list(records_advanced.PROGRESSION_CATEGORIES),
        "rarity_events": list(records_advanced.RARITY_EVENTS),
        "note": "Every category and event has a documented rule in /records/progression and /records/rarity.",
    }


# --------------------------------------------------------------------------
# Detective and anomalies
# --------------------------------------------------------------------------
@router.get("/investigations", tags=["Detective"])
def list_investigations() -> list[dict[str, Any]]:
    return detective.list_investigations()


class InvestigationIn(BaseModel):
    key: str = Field(..., min_length=3, max_length=60)
    params: dict[str, Any] = Field(default_factory=dict)


@router.post("/investigations/query", tags=["Detective"])
def run_investigation(payload: InvestigationIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    return detective.investigate(db, payload.key, payload.params)


@router.get("/discoveries", tags=["Anomaly Hunter"])
def list_discoveries(
    category: str | None = Query(None, description="bowling_outlier, single_innings_run_share, high_scoring_venue, dot_ball_share"),
    format: str | None = None, limit: int = Query(8, ge=1, le=30),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    value, _ = _cached("discoveries", (category, format, limit), {},
                       lambda: anomaly_hunter.discoveries(db, category, format, limit))
    return value


# --------------------------------------------------------------------------
# Dream XI
# --------------------------------------------------------------------------
class DreamTeamIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    owner_key: str = Field("local", max_length=80)
    format: str | None = None
    era_from: int | None = Field(None, ge=1800, le=2100)
    era_to: int | None = Field(None, ge=1800, le=2100)
    country_filter: str | None = Field(None, max_length=60)
    players: list[dict[str, Any]] = Field(default_factory=list)


class DreamTeamUpdateIn(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=80)
    format: str | None = None
    era_from: int | None = None
    era_to: int | None = None
    country_filter: str | None = None
    is_public: bool | None = None
    captain_player_id: int | None = None
    vice_captain_player_id: int | None = None
    players: list[dict[str, Any]] | None = None


@router.get("/dream-teams", tags=["Dream XI"])
def list_dream_teams(owner_key: str | None = None, public_only: bool = False,
                     limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
                     db: Session = Depends(get_db)) -> dict[str, Any]:
    return dream_xi.list_teams(db, owner_key, public_only, limit, offset)


@router.post("/dream-teams", tags=["Dream XI"], status_code=201)
def create_dream_team(payload: DreamTeamIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    return dream_xi.create_team(db, payload.model_dump())


@router.get("/dream-teams/compare", tags=["Dream XI"])
def compare_dream_teams(team_a: int = Query(..., ge=1), team_b: int = Query(..., ge=1),
                        db: Session = Depends(get_db)) -> dict[str, Any]:
    return dream_xi.compare_teams(db, team_a, team_b)


@router.get("/dream-teams/{team_id}", tags=["Dream XI"])
def get_dream_team(team_id: int = Path(..., ge=1), db: Session = Depends(get_db)) -> dict[str, Any]:
    return dream_xi.evaluate_team(db, team_id)


@router.patch("/dream-teams/{team_id}", tags=["Dream XI"])
def update_dream_team(team_id: int, payload: DreamTeamUpdateIn, owner_key: str | None = None,
                      db: Session = Depends(get_db)) -> dict[str, Any]:
    return dream_xi.update_team(db, team_id, payload.model_dump(exclude_unset=True), owner_key)


@router.delete("/dream-teams/{team_id}", tags=["Dream XI"])
def delete_dream_team(team_id: int = Path(..., ge=1), owner_key: str | None = None,
                      db: Session = Depends(get_db)) -> dict[str, Any]:
    return dream_xi.delete_team(db, team_id, owner_key)


@router.post("/dream-teams/{team_id}/share", tags=["Dream XI"])
def share_dream_team(team_id: int, owner_key: str = Query(...), is_public: bool = True,
                     db: Session = Depends(get_db)) -> dict[str, Any]:
    return dream_xi.publish_team(db, team_id, owner_key, is_public)


# --------------------------------------------------------------------------
# Knowledge
# --------------------------------------------------------------------------
@router.get("/knowledge/rules", tags=["Knowledge"])
def knowledge_rules() -> dict[str, Any]:
    return knowledge.rules()


@router.get("/knowledge/rules/{slug}", tags=["Knowledge"])
def knowledge_rule(slug: str) -> dict[str, Any]:
    section = knowledge.rules_section(slug)
    if section is None:
        raise NotFoundError("rule section", slug)
    return section


@router.get("/knowledge/field", tags=["Knowledge"])
def knowledge_field() -> dict[str, Any]:
    return knowledge.field_positions()


@router.get("/knowledge/bowling", tags=["Knowledge"])
def knowledge_bowling() -> dict[str, Any]:
    return knowledge.bowling_education()


@router.get("/knowledge/batting", tags=["Knowledge"])
def knowledge_batting() -> dict[str, Any]:
    return knowledge.batting_education()


@router.get("/knowledge/challenges", tags=["Knowledge"])
def knowledge_challenges(topic: str | None = None) -> dict[str, Any]:
    return knowledge.challenges_for_topic(topic)


class AnswerIn(BaseModel):
    challenge_id: str = Field(..., min_length=2, max_length=60)
    answer: str = Field(..., min_length=1, max_length=120)


@router.post("/knowledge/challenges/answer", tags=["Knowledge"])
def knowledge_answer(payload: AnswerIn) -> dict[str, Any]:
    return knowledge.check_answer(payload.challenge_id, payload.answer)


# --------------------------------------------------------------------------
# Ball-by-ball archaeology
# --------------------------------------------------------------------------
@router.get("/innings/search", tags=["Archaeology"])
def search_innings(q: str = Query("", max_length=80), limit: int = Query(12, ge=1, le=30),
                   db: Session = Depends(get_db)) -> dict[str, Any]:
    return archaeology.search_innings(db, q, limit)


@router.get("/innings/{innings_id}/deliveries", tags=["Archaeology"])
def innings_deliveries(innings_id: int = Path(..., ge=1), over_from: int | None = None,
                       over_to: int | None = None, page: int = Query(1, ge=1),
                       page_size: int = Query(60, ge=1, le=200),
                       db: Session = Depends(get_db)) -> dict[str, Any]:
    return archaeology.deliveries(db, innings_id, over_from, over_to, page, page_size)


@router.get("/innings/{innings_id}/turning-points", tags=["Archaeology"])
def innings_turning_points(innings_id: int = Path(..., ge=1), db: Session = Depends(get_db)) -> dict[str, Any]:
    return archaeology.turning_points(db, innings_id)


# --------------------------------------------------------------------------
# Venue universe
# --------------------------------------------------------------------------
@router.get("/venues/search", tags=["Stadium Universe"])
def search_venues(q: str = Query("", max_length=80), country: str | None = None,
                  limit: int = Query(20, ge=1, le=50), db: Session = Depends(get_db)) -> dict[str, Any]:
    return venue_universe.venue_search(db, q, country, limit)


@router.get("/venues/{venue_id}/universe", tags=["Stadium Universe"])
def venue_universe_profile(venue_id: int = Path(..., ge=1), db: Session = Depends(get_db)) -> dict[str, Any]:
    value, _ = _cached("venue_universe", (venue_id,), {}, lambda: venue_universe.venue_profile(db, venue_id))
    return value


@router.get("/venues/compare", tags=["Stadium Universe"])
def compare_venues(venue_ids: str = Query(..., description="Comma separated venue ids (2-4)"),
                   db: Session = Depends(get_db)) -> dict[str, Any]:
    ids = [int(v) for v in venue_ids.split(",") if v.strip().isdigit()]
    value, _ = _cached("venue_compare", (tuple(ids),), {}, lambda: venue_universe.compare_venues(db, ids))
    return value


# --------------------------------------------------------------------------
# Atlas
# --------------------------------------------------------------------------
@router.get("/cricket-atlas", tags=["Atlas"])
def cricket_atlas(db: Session = Depends(get_db)) -> dict[str, Any]:
    value, _ = _cached("atlas", (), {}, lambda: atlas.atlas_list(db))
    return value


@router.get("/cricket-atlas/{country}", tags=["Atlas"])
def cricket_atlas_country(country: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    value, _ = _cached("atlas_country", (country,), {}, lambda: atlas.country_profile(db, country))
    return value


# --------------------------------------------------------------------------
# Graph
# --------------------------------------------------------------------------
@router.get("/graph", tags=["Graph"])
def graph_overview(db: Session = Depends(get_db)) -> dict[str, Any]:
    value, _ = _cached("graph_overview", (), {}, lambda: graph_service.graph_overview(db))
    return value


@router.get("/graph/search", tags=["Graph"])
def graph_search(q: str = Query(..., min_length=2, max_length=60), limit: int = Query(10, ge=1, le=30),
                 db: Session = Depends(get_db)) -> dict[str, Any]:
    return graph_service.search_entities(db, q, limit)


@router.get("/graph/{entity_type}/{entity_id}", tags=["Graph"])
def graph_neighbors(entity_type: str, entity_id: int = Path(..., ge=1),
                    limit: int = Query(25, ge=1, le=100), db: Session = Depends(get_db)) -> dict[str, Any]:
    value, _ = _cached("graph_neighbors", (entity_type, entity_id, limit), {},
                       lambda: graph_service.neighbors(db, entity_type, entity_id, limit))
    return value


# --------------------------------------------------------------------------
# Daily discovery and personal universe
# --------------------------------------------------------------------------
@router.get("/daily/briefing", tags=["Daily"])
def daily_briefing(day: date | None = None, format: str | None = None,
                   db: Session = Depends(get_db)) -> dict[str, Any]:
    value, _ = _cached("daily_briefing", (day, format), {}, lambda: daily.daily_briefing(db, day, format))
    return value


@router.get("/daily/challenge", tags=["Daily"])
def daily_challenge(day: date | None = None, owner_key: str | None = None,
                    db: Session = Depends(get_db)) -> dict[str, Any]:
    return daily.daily_challenge(db, day, owner_key)


class ChallengeAnswerIn(BaseModel):
    owner_key: str = Field(..., min_length=1, max_length=80)
    day: date | None = None
    answer: str = Field(..., min_length=1, max_length=120)


@router.post("/daily/challenge/answer", tags=["Daily"])
def daily_challenge_answer(payload: ChallengeAnswerIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    return daily.submit_challenge(db, payload.owner_key, payload.day, payload.answer)


@router.get("/daily/challenge/history", tags=["Daily"])
def daily_challenge_history(owner_key: str = Query(...), limit: int = Query(30, ge=1, le=100),
                            db: Session = Depends(get_db)) -> dict[str, Any]:
    return daily.challenge_history(db, owner_key, limit)


@router.get("/favorites", tags=["Personal universe"])
def list_favorites(owner_key: str = Query(...), db: Session = Depends(get_db)) -> dict[str, Any]:
    return daily.list_favorites(db, owner_key)


class FavoriteIn(BaseModel):
    owner_key: str = Field(..., min_length=1, max_length=80)
    entity_type: str = Field(..., min_length=2, max_length=30)
    entity_id: str = Field(..., min_length=1, max_length=80)
    label: str = Field("", max_length=200)


@router.post("/favorites", tags=["Personal universe"], status_code=201)
def add_favorite(payload: FavoriteIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    return daily.add_favorite(db, payload.owner_key, payload.entity_type, payload.entity_id, payload.label)


@router.get("/favorites/feed", tags=["Personal universe"])
def personal_feed(owner_key: str = Query(...), db: Session = Depends(get_db)) -> dict[str, Any]:
    return daily.personal_feed(db, owner_key)


@router.delete("/favorites/{favorite_id}", tags=["Personal universe"])
def remove_favorite(favorite_id: int = Path(..., ge=1), owner_key: str = Query(...),
                    db: Session = Depends(get_db)) -> dict[str, Any]:
    return daily.remove_favorite(db, owner_key, favorite_id)


# --------------------------------------------------------------------------
# Prediction arena (status only: no fixtures source)
# --------------------------------------------------------------------------
@router.get("/predictions/status", tags=["Prediction Arena"])
def prediction_status(db: Session = Depends(get_db)) -> dict[str, Any]:
    return prediction_arena.arena_status(db)


@router.get("/predictions/leaderboard", tags=["Prediction Arena"])
def prediction_leaderboard(db: Session = Depends(get_db)) -> dict[str, Any]:
    return prediction_arena.leaderboard(db)


# --------------------------------------------------------------------------
# Community leaderboards
# --------------------------------------------------------------------------
@router.get("/community/leaderboards", tags=["Community"])
def community_leaderboards(limit: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)) -> dict[str, Any]:
    value, _ = _cached("community_lb", (limit,), {}, lambda: community_svc.community_leaderboards(db, limit))
    return value
