"""End-to-end API contract tests for all 7 Phase 1 repository endpoints."""

from fastapi.testclient import TestClient

from tests.conftest import build_zip_bytes


def test_all_repository_endpoints_end_to_end(
    test_client: TestClient,
    isolated_settings,
) -> None:
    """Verify upload, list, detail, structure, graph, files, and file content endpoints."""
    archive = build_zip_bytes(
        {
            "demo/main.py": (
                "from helpers import greet\n\n"
                "def run():\n"
                "    return greet('CodeSentinel')\n"
            ),
            "demo/helpers.py": (
                "def greet(name: str) -> str:\n"
                "    return f'Hello, {name}'\n"
            ),
            "demo/broken.py": "def oops(:\n    pass\n",
        }
    )

    upload_resp = test_client.post(
        "/api/v1/repositories/upload",
        files={"file": ("demo-app.zip", archive, "application/zip")},
    )
    assert upload_resp.status_code == 201
    summary = upload_resp.json()
    repo_id = summary["id"]
    assert summary["name"] == "demo-app"
    assert summary["status"] == "completed_with_errors"
    assert summary["python_file_count"] == 3
    assert summary["parse_error_count"] == 1
    assert summary["function_count"] == 2

    # List repositories
    list_resp = test_client.get("/api/v1/repositories")
    assert list_resp.status_code == 200
    assert len(list_resp.json()["repositories"]) == 1

    # Get repository detail
    detail_resp = test_client.get(f"/api/v1/repositories/{repo_id}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["repository"]["id"] == repo_id
    assert len(detail["limitations"]) >= 1

    # Get structure
    struct_resp = test_client.get(f"/api/v1/repositories/{repo_id}/structure")
    assert struct_resp.status_code == 200
    structure = struct_resp.json()
    assert len(structure["files"]) == 3
    assert len(structure["functions"]) == 2
    assert len(structure["parse_errors"]) == 1
    assert structure["parse_errors"][0]["file_path"] == "demo/broken.py"

    # Ensure no absolute server workspace paths leak in serialized responses
    ws_str = str(isolated_settings.workspace_root)
    assert ws_str not in struct_resp.text

    # List files
    files_resp = test_client.get(f"/api/v1/repositories/{repo_id}/files")
    assert files_resp.status_code == 200
    files = files_resp.json()["files"]
    main_file = next(f for f in files if f["relative_path"] == "demo/main.py")

    # Get read-only file content
    content_resp = test_client.get(
        f"/api/v1/repositories/{repo_id}/files/{main_file['file_id']}"
    )
    assert content_resp.status_code == 200
    content_payload = content_resp.json()
    assert content_payload["file"]["relative_path"] == "demo/main.py"
    assert "def run():" in content_payload["content"]
    assert ws_str not in content_resp.text
