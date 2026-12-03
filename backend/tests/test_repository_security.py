"""Repository ingestion, ZIP security, dependency graph, and isolation tests."""

import os
from pathlib import Path
import stat

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.main import create_app
from tests.conftest import build_raw_zip_bytes, build_zip_bytes


def test_multifile_nested_repo_graph_and_ignored_dirs(test_client: TestClient) -> None:
    """Cases 16, 17, 18, 19 & 21: Multi-file nested repo, internal/external imports, ignored dirs."""
    archive = build_zip_bytes(
        {
            "myproj/main.py": "import os\nfrom services.user_service import get_user\n\ndef main():\n    return get_user(1)\n",
            "myproj/services/__init__.py": "",
            "myproj/services/user_service.py": "from ..models.user import User\n\ndef get_user(uid):\n    return User(uid)\n",
            "myproj/models/__init__.py": "",
            "myproj/models/user.py": "class User:\n    def __init__(self, uid):\n        self.uid = uid\n",
            "myproj/__pycache__/cached.py": "def should_ignore():\n    pass\n",
            "myproj/.venv/lib.py": "def should_ignore_venv():\n    pass\n",
            "myproj/node_modules/mod.py": "def should_ignore_nm():\n    pass\n",
        }
    )

    resp = test_client.post(
        "/api/v1/repositories/upload",
        files={"file": ("myproj.zip", archive, "application/zip")},
    )
    assert resp.status_code == 201
    summary = resp.json()
    repo_id = summary["id"]
    assert summary["python_file_count"] == 5
    assert summary["internal_module_count"] == 5
    assert summary["parse_error_count"] == 0

    graph_resp = test_client.get(f"/api/v1/repositories/{repo_id}/graph")
    assert graph_resp.status_code == 200
    graph = graph_resp.json()

    edges = {(e["source"], e["target"]): e["kind"] for e in graph["edges"]}
    assert edges[("main", "services.user_service")] == "internal"
    assert edges[("services.user_service", "models.user")] == "internal"
    assert edges[("main", "external:os")] == "external"


def test_circular_imports_detected(test_client: TestClient) -> None:
    """Case 20: Detect circular internal imports via NetworkX."""
    archive = build_zip_bytes(
        {
            "a.py": "import b\ndef fa():\n    return 1\n",
            "b.py": "import a\ndef fb():\n    return 2\n",
        }
    )
    resp = test_client.post(
        "/api/v1/repositories/upload",
        files={"file": ("circular.zip", archive, "application/zip")},
    )
    assert resp.status_code == 201
    summary = resp.json()
    assert summary["circular_dependency_count"] == 1

    graph = test_client.get(f"/api/v1/repositories/{summary['id']}/graph").json()
    assert len(graph["circular_dependencies"]) == 1
    assert set(graph["circular_dependencies"][0]["cycle"]) == {"a", "b"}
    assert all(n["in_cycle"] for n in graph["nodes"] if n["id"] in {"a", "b"})


def test_repo_with_no_python_files(test_client: TestClient) -> None:
    """Case 22: Repository containing no Python files succeeds with zero counts."""
    archive = build_zip_bytes({"README.md": "# No python here\n", "notes.txt": "hello\n"})
    resp = test_client.post(
        "/api/v1/repositories/upload",
        files={"file": ("docs-only.zip", archive, "application/zip")},
    )
    assert resp.status_code == 201
    summary = resp.json()
    assert summary["python_file_count"] == 0
    assert summary["total_files_discovered"] == 2
    assert summary["status"] == "completed"

    graph = test_client.get(f"/api/v1/repositories/{summary['id']}/graph").json()
    assert graph["nodes"] == []
    assert graph["edges"] == []


@pytest.mark.parametrize(
    "bad_archive_builder",
    [
        lambda: b"not-a-zip-archive-at-all",
        lambda: build_raw_zip_bytes([("../escape.py", "print(1)", None)]),
        lambda: build_raw_zip_bytes([("sub/../../escape.py", "print(1)", None)]),
        lambda: build_raw_zip_bytes([("/etc/passwd", "root:x:0:0", None)]),
        lambda: build_raw_zip_bytes([("C:\\Windows\\evil.py", "print(1)", None)]),
        lambda: build_raw_zip_bytes(
            [("link.py", "/etc/passwd", stat.S_IFLNK | 0o777)]
        ),
        lambda: build_raw_zip_bytes(
            [("dup.py", "a=1", None), ("dup.py", "a=2", None)]
        ),
    ],
    ids=[
        "malformed_zip",
        "relative_traversal",
        "nested_traversal",
        "absolute_unix_path",
        "absolute_windows_path",
        "symlink_entry",
        "duplicate_path",
    ],
)
def test_unsafe_or_malformed_zips_rejected(
    test_client: TestClient,
    isolated_settings: Settings,
    bad_archive_builder,
) -> None:
    """Cases 23, 24, 25, 26 + symlink guard: Reject unsafe ZIPs without writing outside workspace."""
    payload = bad_archive_builder()
    resp = test_client.post(
        "/api/v1/repositories/upload",
        files={"file": ("bad.zip", payload, "application/zip")},
    )
    assert resp.status_code == 400
    assert not (isolated_settings.workspace_root.parent / "escape.py").exists()


def test_excessive_upload_extracted_ratio_and_file_count(tmp_path: Path) -> None:
    """Cases 27, 28 & 29: Enforce upload size, extracted size, compression ratio, and file count limits."""
    tight_settings = Settings(
        environment="test",
        workspace_root=tmp_path / "ws",
        max_upload_bytes=2000,
        max_extracted_bytes=3000,
        max_file_count=3,
        max_compression_ratio=20.0,
        compression_ratio_min_bytes=1024,
    )
    client = TestClient(create_app(tight_settings))

    # Case 27: Excessive compressed upload size
    noisy_bytes = os.urandom(4096)
    oversized_upload = build_zip_bytes({"blob.bin": noisy_bytes})
    assert len(oversized_upload) > 2000
    r1 = client.post(
        "/api/v1/repositories/upload",
        files={"file": ("big.zip", oversized_upload, "application/zip")},
    )
    assert r1.status_code == 413

    # Case 28: Excessive extracted size / compression ratio
    repetitive = "a = 1\n" * 1000  # ~6000 bytes, compresses tiny
    bomb_like = build_zip_bytes({"big.py": repetitive})
    assert len(bomb_like) < 2000
    r2 = client.post(
        "/api/v1/repositories/upload",
        files={"file": ("bomb.zip", bomb_like, "application/zip")},
    )
    assert r2.status_code == 413

    # Case 29: Excessive file count
    many_files = build_zip_bytes({f"f{i}.py": "x=1\n" for i in range(5)})
    r3 = client.post(
        "/api/v1/repositories/upload",
        files={"file": ("many.zip", many_files, "application/zip")},
    )
    assert r3.status_code == 413


def test_invalid_ids_and_path_manipulation(test_client: TestClient) -> None:
    """Cases 30, 31 & 32: Reject invalid repository/file IDs and outside-repo file access."""
    archive = build_zip_bytes({"app.py": "x = 1\n"})
    upload = test_client.post(
        "/api/v1/repositories/upload",
        files={"file": ("repo.zip", archive, "application/zip")},
    )
    repo_id = upload.json()["id"]

    # Invalid repository IDs (path traversal & nonexistent valid-format ID)
    assert test_client.get("/api/v1/repositories/not-a-valid-id!").status_code == 400
    assert test_client.get("/api/v1/repositories/0000000000000000").status_code == 404

    # Invalid file IDs and nonexistent valid-format file ID
    assert (
        test_client.get(f"/api/v1/repositories/{repo_id}/files/..%2F..%2Fetc%2Fpasswd").status_code
        in (400, 404)
    )
    assert (
        test_client.get(f"/api/v1/repositories/{repo_id}/files/bad-file-id").status_code == 400
    )
    assert (
        test_client.get(f"/api/v1/repositories/{repo_id}/files/0000000000000000").status_code
        == 404
    )
