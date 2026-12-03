"""System status service reporting live health and honest capability availability."""

from datetime import datetime, timezone

from app.core.config import Settings
from app.schemas.health import CapabilityStatus, HealthResponse

_PLATFORM_CAPABILITIES: tuple[CapabilityStatus, ...] = (
    CapabilityStatus(
        id="platform-health",
        name="Platform Health & API Foundation",
        phase="Phase 0",
        status="available",
        description="Core FastAPI service, typed configuration, and health reporting.",
    ),
    CapabilityStatus(
        id="repository-onboarding",
        name="Repository Onboarding & Safe Extraction",
        phase="Phase 1",
        status="available",
        description="Untrusted ZIP upload with ZIP Slip, symlink, size, and ratio guards.",
    ),
    CapabilityStatus(
        id="python-ast-intelligence",
        name="Python AST & Structure Extraction",
        phase="Phase 1",
        status="available",
        description="Deterministic extraction of modules, classes, functions, imports, and static call statuses.",
    ),
    CapabilityStatus(
        id="dependency-call-graph",
        name="Module Dependency Graph",
        phase="Phase 1",
        status="available",
        description="NetworkX module import graph with internal/external classification and cycle detection.",
    ),
    CapabilityStatus(
        id="security-attack-surface",
        name="Security Scanning & Attack Surface Analysis",
        phase="Phase 2+",
        status="planned",
        description="Semgrep static vulnerability scanning and entry-point attack surface mapping.",
    ),
    CapabilityStatus(
        id="change-impact",
        name="Change Impact Analysis",
        phase="Phase 4",
        status="planned",
        description="Graph-backed blast-radius analysis for proposed code modifications.",
    ),
    CapabilityStatus(
        id="ai-reasoning-remediation",
        name="AI Contextual Reasoning & Remediation",
        phase="Phase 5",
        status="planned",
        description="Evidence-grounded vulnerability explanations and patch proposals.",
    ),
    CapabilityStatus(
        id="patch-validation",
        name="Isolated Patch Validation & Reporting",
        phase="Phase 6",
        status="planned",
        description="Human-approved diff application, sandboxed test runs, and security reports.",
    ),
)


def get_system_health(settings: Settings) -> HealthResponse:
    """Build the current platform health and capability status response."""
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        current_phase=settings.current_phase,
        timestamp_utc=datetime.now(timezone.utc).isoformat(),
        capabilities=list(_PLATFORM_CAPABILITIES),
    )
