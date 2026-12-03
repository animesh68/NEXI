"""Version 1 API router aggregating domain route modules."""

from fastapi import APIRouter

from app.api.routes.health import router as health_router
from app.api.routes.repositories import router as repositories_router

api_v1_router = APIRouter()
api_v1_router.include_router(health_router)
api_v1_router.include_router(repositories_router)
