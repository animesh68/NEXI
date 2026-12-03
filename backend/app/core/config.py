"""Typed application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEFAULT_WORKSPACE_ROOT = Path(__file__).resolve().parents[2] / "data" / "workspaces"


class Settings(BaseSettings):
    """Application configuration for CodeSentinel backend."""

    app_name: str = "CodeSentinel"
    app_version: str = "0.1.0"
    environment: str = "development"
    api_v1_prefix: str = "/api/v1"
    current_phase: str = "Phase 1: Repository Intelligence"
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
    )

    # Repository onboarding and static analysis safety limits
    workspace_root: Path = _DEFAULT_WORKSPACE_ROOT
    max_upload_bytes: int = 10 * 1024 * 1024  # 10 MB compressed ZIP
    max_extracted_bytes: int = 50 * 1024 * 1024  # 50 MB total extracted size
    max_file_count: int = 2000
    max_compression_ratio: float = 100.0
    compression_ratio_min_bytes: int = 64 * 1024
    max_source_file_bytes: int = 1 * 1024 * 1024  # 1 MB per Python source file

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
