"""Tests for the health endpoint and application configuration."""

from datetime import datetime
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_health_endpoint_returns_ok_and_capabilities(tmp_path: Path) -> None:
    """Verify /api/v1/health returns valid status, metadata, and honest capability flags."""
    app = create_app(Settings(environment="test", workspace_root=tmp_path))
    client = TestClient(app)

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "CodeSentinel"
    assert payload["version"] == "0.1.0"
    assert payload["environment"] == "test"
    assert payload["current_phase"] == "Phase 1: Repository Intelligence"

    parsed_ts = datetime.fromisoformat(payload["timestamp_utc"])
    assert parsed_ts.tzinfo is not None

    capabilities = {item["id"]: item for item in payload["capabilities"]}
    assert capabilities["platform-health"]["status"] == "available"
    assert capabilities["repository-onboarding"]["status"] == "available"
    assert capabilities["python-ast-intelligence"]["status"] == "available"
    assert capabilities["dependency-call-graph"]["status"] == "available"
    assert capabilities["security-attack-surface"]["status"] == "planned"
    assert capabilities["ai-reasoning-remediation"]["status"] == "planned"


def test_cors_allows_configured_frontend_origin(tmp_path: Path) -> None:
    """Verify CORS headers are returned for the configured Vite dev origin."""
    app = create_app(
        Settings(cors_origins=["http://localhost:5173"], workspace_root=tmp_path)
    )
    client = TestClient(app)

    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_unknown_route_returns_404(tmp_path: Path) -> None:
    """Verify unimplemented endpoints return 404 rather than placeholder data."""
    app = create_app(Settings(environment="test", workspace_root=tmp_path))
    client = TestClient(app)

    response = client.get("/api/v1/nonexistent")

    assert response.status_code == 404
