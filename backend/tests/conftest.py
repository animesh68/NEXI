"""Shared Pytest fixtures and ZIP archive builders for Phase 1 tests."""

import io
from pathlib import Path
import stat
import zipfile

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.main import create_app


def build_zip_bytes(entries: dict[str, bytes | str]) -> bytes:
    """Create an in-memory ZIP archive from relative path -> content pairs."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path, content in entries.items():
            data = content.encode("utf-8") if isinstance(content, str) else content
            zf.writestr(path, data)
    return buf.getvalue()


def build_raw_zip_bytes(entries: list[tuple[str, bytes | str, int | None]]) -> bytes:
    """Create an in-memory ZIP archive allowing custom raw ZipInfo paths and Unix modes."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for raw_name, content, unix_mode in entries:
            info = zipfile.ZipInfo(raw_name)
            if unix_mode is not None:
                info.external_attr = (unix_mode & 0xFFFF) << 16
            else:
                info.external_attr = (stat.S_IFREG | 0o644) << 16
            data = content.encode("utf-8") if isinstance(content, str) else content
            zf.writestr(info, data)
    return buf.getvalue()


@pytest.fixture
def isolated_settings(tmp_path: Path) -> Settings:
    """Provide isolated backend Settings backed by a temporary workspace directory."""
    return Settings(
        environment="test",
        workspace_root=tmp_path / "workspaces",
    )


@pytest.fixture
def test_client(isolated_settings: Settings) -> TestClient:
    """Provide a FastAPI TestClient using isolated temporary storage."""
    app = create_app(isolated_settings)
    return TestClient(app)
