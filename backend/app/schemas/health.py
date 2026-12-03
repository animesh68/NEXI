"""Health and platform capability schemas."""

from typing import Literal

from pydantic import BaseModel


CapabilityState = Literal["available", "planned"]


class CapabilityStatus(BaseModel):
    """Represents the availability of a platform capability."""

    id: str
    name: str
    phase: str
    status: CapabilityState
    description: str


class HealthResponse(BaseModel):
    """Structured health and phase status returned by /api/v1/health."""

    status: Literal["ok"]
    service: str
    version: str
    environment: str
    current_phase: str
    timestamp_utc: str
    capabilities: list[CapabilityStatus]
