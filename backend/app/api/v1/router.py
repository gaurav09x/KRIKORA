"""API v1 router."""
from fastapi import APIRouter

from app.api.v1.endpoints import app as app_release, catalog, community, insights, intelligence

api_router = APIRouter(prefix="/api/v1")
# Expansion routes are registered first so static paths such as /records/progression
# and /venues/search resolve before the parameterised catalog routes (/records/{topic}, /venues/{venue_id}).
api_router.include_router(app_release.router)
api_router.include_router(insights.router)
api_router.include_router(catalog.router)
api_router.include_router(community.router)
api_router.include_router(intelligence.router)
