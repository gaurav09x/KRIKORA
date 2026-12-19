"""Community scoring API. All records are labelled COMMUNITY_UNVERIFIED and
kept in separate tables from official match data."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Header, Path, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import require_admin
from app.models import AuditLog, CommunityMatch
from app.services import community as svc

router = APIRouter(prefix="/community", tags=["Community"])


class CommunityMatchCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    venue_text: str = Field("", max_length=200)
    team1_name: str = Field(..., min_length=1, max_length=120)
    team2_name: str = Field(..., min_length=1, max_length=120)
    team1_players: list[str] = Field(default_factory=list, max_length=11)
    team2_players: list[str] = Field(default_factory=list, max_length=11)
    overs_limit: int = Field(20, ge=1, le=50)
    scorer_name: str = Field(..., min_length=1, max_length=120)


class CommunityEventIn(BaseModel):
    client_event_id: str = Field(..., min_length=4, max_length=64)
    innings_number: int = Field(1, ge=1, le=2)
    batter_name: str = Field(..., min_length=1, max_length=120)
    bowler_name: str = Field(..., min_length=1, max_length=120)
    non_striker_name: str = Field("", max_length=120)
    batter_runs: int = Field(0, ge=0, le=6)
    extra_runs: int = Field(0, ge=0, le=10)
    extra_type: str = Field("", max_length=10)
    wicket_kind: str = Field("", max_length=40)
    player_out: str = Field("", max_length=120)


class CommunityCorrectionIn(BaseModel):
    reason: str = Field(..., min_length=3, max_length=300)
    innings_number: int | None = Field(None, ge=1, le=2)
    batter_name: str | None = None
    bowler_name: str | None = None
    non_striker_name: str | None = None
    batter_runs: int | None = Field(None, ge=0, le=6)
    extra_runs: int | None = Field(None, ge=0, le=10)
    extra_type: str | None = None
    wicket_kind: str | None = None
    player_out: str | None = None


class CommunityCompleteIn(BaseModel):
    winner: str | None = None
    result_text: str | None = Field(None, max_length=250)


class AbuseReportIn(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)
    reporter: str = Field("anonymous", max_length=120)


@router.get("/matches")
def list_matches(published_only: bool = True, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                 db: Session = Depends(get_db)) -> dict[str, Any]:
    return svc.list_community_matches(db, published_only=published_only, page=page, page_size=page_size)


@router.post("/matches", status_code=201)
def create_match(payload: CommunityMatchCreate, db: Session = Depends(get_db)) -> dict[str, Any]:
    return svc.create_match(db, payload.model_dump())


@router.get("/matches/{match_id}/scorecard")
def get_scorecard(match_id: int = Path(..., ge=1), db: Session = Depends(get_db)) -> dict[str, Any]:
    return svc.scorecard(db, match_id)


@router.post("/matches/{match_id}/events", status_code=201)
def add_event(match_id: int, payload: CommunityEventIn, x_scorer_key: str = Header("", alias="X-Scorer-Key"),
              db: Session = Depends(get_db)) -> dict[str, Any]:
    return svc.add_event(db, match_id, x_scorer_key, payload.model_dump())


@router.post("/matches/{match_id}/events/{event_id}/correct")
def correct_event(match_id: int, event_id: int, payload: CommunityCorrectionIn,
                  x_scorer_key: str = Header("", alias="X-Scorer-Key"), db: Session = Depends(get_db)) -> dict[str, Any]:
    return svc.correct_event(db, match_id, event_id, x_scorer_key, payload.model_dump())


@router.post("/matches/{match_id}/publish")
def publish_match(match_id: int, x_scorer_key: str = Header("", alias="X-Scorer-Key"), db: Session = Depends(get_db)) -> dict[str, Any]:
    return svc.publish_match(db, match_id, x_scorer_key)


@router.post("/matches/{match_id}/complete")
def complete_match(match_id: int, payload: CommunityCompleteIn, x_scorer_key: str = Header("", alias="X-Scorer-Key"),
                   db: Session = Depends(get_db)) -> dict[str, Any]:
    return svc.complete_match(db, match_id, x_scorer_key, winner=payload.winner, result_text=payload.result_text)


@router.get("/matches/{match_id}/audit")
def match_audit(match_id: int = Path(..., ge=1), db: Session = Depends(get_db)) -> dict[str, Any]:
    return {"match_id": match_id, "history": svc.match_audit(db, match_id)}


@router.post("/matches/{match_id}/report", status_code=201)
def report_abuse(match_id: int, payload: AbuseReportIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    return svc.report_abuse(db, match_id, payload.reason, payload.reporter)


@router.post("/matches/{match_id}/moderate")
def moderate_match(match_id: int, action: str = Query(..., pattern="^(hide|restore|mark_reviewed)$"),
                   request: Request = None, db: Session = Depends(get_db)) -> dict[str, Any]:
    require_admin(request)
    m = db.get(CommunityMatch, match_id)
    if m is None:
        from app.core.errors import NotFoundError
        raise NotFoundError("community match", match_id)
    before = {"published": m.published, "record_type": m.record_type}
    if action == "hide":
        m.published = False
    elif action == "restore":
        m.published = True
    else:
        m.record_type = "COMMUNITY_REVIEWED"
    db.add(AuditLog(entity_type="community_match", entity_id=str(m.id), action=f"moderation_{action}", actor="admin",
                    before=before, after={"published": m.published, "record_type": m.record_type}, reason="Admin moderation"))
    db.commit()
    return {"match": svc.serialize_community_match(m)}
