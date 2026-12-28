"""Intelligence, live-status and misc API endpoints."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import BadRequestError, ServiceUnavailableError
from app.core.config import get_settings
from app.intelligence import predictor
from app.services import live as live_svc
from app.services.intelligence import SUPPORTED_QUESTIONS, answer_query

router = APIRouter(tags=["Intelligence"])


class QueryIn(BaseModel):
    question: str = Field(..., min_length=2, max_length=300)


class PredictIn(BaseModel):
    target: int = Field(..., ge=1, le=600)
    score: int = Field(..., ge=0, le=600)
    overs_completed: float = Field(..., ge=0, le=50)
    wickets_lost: int = Field(..., ge=0, le=10)
    overs_limit: int = Field(20, ge=1, le=50)


@router.post("/intelligence/query")
def structured_query(payload: QueryIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    return answer_query(db, payload.question)


@router.get("/intelligence/query/examples")
def query_examples() -> dict[str, Any]:
    return {
        "examples": SUPPORTED_QUESTIONS,
        "note": "Questions are mapped to predefined, parameterised database queries. Unsupported questions get an honest 'not supported' answer.",
    }


@router.post("/intelligence/predict/chase")
def predict_chase(payload: PredictIn) -> dict[str, Any]:
    try:
        return predictor.predict_chase(payload.target, payload.score, payload.overs_completed,
                                       payload.wickets_lost, payload.overs_limit)
    except RuntimeError as exc:
        raise ServiceUnavailableError(str(exc))


@router.get("/intelligence/predict/model")
def model_info() -> dict[str, Any]:
    model, metrics = predictor.load_model()
    if model is None:
        return {"trained": False, "message": "Model is not trained. Run: python -m app.intelligence.predictor train"}
    return {"trained": True, "metrics": metrics}


# --------------------------------------------------------------------------
# Live (zero-cost gate): honestly disabled
# --------------------------------------------------------------------------
@router.get("/live/status")
def live_status(db: Session = Depends(get_db)) -> dict[str, Any]:
    return live_svc.live_status(db)


@router.get("/live/matches")
def live_matches() -> dict[str, Any]:
    return live_svc.live_matches()


@router.get("/live/fixtures")
def live_fixtures(days: int = Query(7, ge=1, le=14)) -> dict[str, Any]:
    return live_svc.live_fixtures(days)


@router.get("/live/recent")
def live_recent(days: int = Query(7, ge=1, le=30)) -> dict[str, Any]:
    return live_svc.live_recent(days)


@router.get("/live/match/{source_id}")
def live_match_detail(source_id: str) -> dict[str, Any]:
    return live_svc.live_match_detail(source_id)


@router.get("/config/brand")
def brand() -> dict[str, Any]:
    s = get_settings()
    return {"brand_name": s.brand_name, "brand_tagline": s.brand_tagline, "api_version": s.api_version,
            "free_product": True, "live_scoring_enabled": bool(live_svc.get_live_provider().status().get("enabled"))}
