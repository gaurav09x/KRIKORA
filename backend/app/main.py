"""KRIKORA FastAPI application."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.db import engine
from app.core.errors import APIError
from app.core.security import RateLimitMiddleware
from app.models import Base
from app.services import live as live_svc

settings = get_settings()
logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO),
                    format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("krikora")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Create missing tables on startup so a fresh local setup works immediately.
    try:
        Base.metadata.create_all(engine)
    except Exception as exc:  # pragma: no cover - startup diagnostic
        logger.error("database not reachable at startup: %s", exc)
    logger.info("%s API started (environment=%s)", settings.brand_name, settings.environment)
    yield


app = FastAPI(
    title=f"{settings.brand_name} API",
    description=(
        "Free worldwide cricket intelligence API: matches, scorecards, players, teams, competitions, "
        "statistics, records, coverage and community scoring. Historical match data provided by Cricsheet "
        "(https://cricsheet.org) under the Open Data Commons Attribution License 1.0."
    ),
    version="1.0.0",
    lifespan=lifespan,
    contact={"name": settings.brand_name},
    license_info={"name": "Data: ODC-By 1.0 (Cricsheet)", "url": "https://opendatacommons.org/licenses/by/1-0/"},
)

app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["X-Cache", "Retry-After"],
)


@app.exception_handler(APIError)
async def api_error_handler(_request: Request, exc: APIError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code,
                        content={"error": {"code": exc.code, "message": exc.message, "details": exc.details}})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = [{"loc": list(e.get("loc", [])), "msg": e.get("msg"), "type": e.get("type")} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"error": {"code": "VALIDATION_ERROR", "message": "Invalid request parameters", "details": {"errors": errors}}})


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code,
                        content={"error": {"code": f"HTTP_{exc.status_code}", "message": str(exc.detail), "details": {}}})


@app.exception_handler(Exception)
async def unhandled_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.exception("unhandled error: %s", exc)
    return JSONResponse(status_code=500, content={"error": {"code": "INTERNAL_ERROR", "message": "Unexpected server error", "details": {}}})


@app.get("/", tags=["Meta"])
def root() -> dict[str, Any]:
    return {
        "brand": settings.brand_name, "tagline": settings.brand_tagline,
        "description": "Free worldwide cricket scores, statistics, history and intelligence.",
        "docs": "/docs", "openapi": "/openapi.json", "api": "/api/v1",
        "free": True,
        "live_scoring_enabled": bool(live_svc.get_live_provider().status().get("enabled")),
        "data_attribution": "Match data provided by Cricsheet (https://cricsheet.org), licensed under ODC-By 1.0.",
    }


app.include_router(api_router)
