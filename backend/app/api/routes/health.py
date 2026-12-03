"""Health check endpoints."""

from fastapi import APIRouter, Depends, Request

from app.core.config import Settings, get_settings
from app.schemas.health import HealthResponse
from app.services.system import get_system_health

router = APIRouter(tags=["health"])


def get_app_settings(request: Request) -> Settings:
    """Resolve settings attached to app state, falling back to cached defaults."""
    return getattr(request.app.state, "settings", None) or get_settings()


@router.get("/health", response_model=HealthResponse, summary="Get platform health and phase status")
def read_health(settings: Settings = Depends(get_app_settings)) -> HealthResponse:
    """Return live backend health status and implemented vs planned capabilities."""
    return get_system_health(settings)
