# CodeSentinel API Reference (Phase 1)

Base prefix: `/api/v1`

---

## Health

### `GET /api/v1/health`
Returns backend liveness, active phase, and honest capability availability (`available` vs `planned`).

---

## Repositories

All repository and file identifiers are validated strictly (`repository_id`: `^[a-f0-9]{12,32}$`, `file_id`: `^[a-f0-9]{16}$`). Server filesystem paths are never returned in responses.

### `POST /api/v1/repositories/upload`
Upload a `.zip` archive via `multipart/form-data` (field name: `file`).
- **201 Created**: `RepositorySummary` with analysis counts and status (`completed` or `completed_with_errors`).
- **400 Bad Request**: Invalid/malformed ZIP, non-`.zip` extension, path traversal, absolute paths, symlinks, or duplicate entries.
- **413 Content Too Large**: Exceeds `max_upload_bytes`, `max_extracted_bytes`, `max_file_count`, or `max_compression_ratio`.

### `GET /api/v1/repositories`
Returns `RepositoryListResponse` (`{"repositories": [...]}`) sorted newest first.

### `GET /api/v1/repositories/{repository_id}`
Returns `RepositoryDetailResponse` containing `repository` (`RepositorySummary`) and `limitations` (list of static-analysis caveats).
- **400**: Invalid `repository_id` format.
- **404**: Repository not found.

### `GET /api/v1/repositories/{repository_id}/structure`
Returns `RepositoryStructureResponse` containing `repository`, `files`, `functions`, `classes`, `imports`, and `parse_errors`.

### `GET /api/v1/repositories/{repository_id}/graph`
Returns `DependencyGraphResponse` containing `nodes`, `edges`, `internal_module_count`, `external_dependency_count`, `unresolved_dependency_count`, and `circular_dependencies`.

### `GET /api/v1/repositories/{repository_id}/files`
Returns `RepositoryFilesResponse` (`{"repository_id": ..., "files": [...]}`).

### `GET /api/v1/repositories/{repository_id}/files/{file_id}`
Returns `RepositoryFileContentResponse` with read-only UTF-8 file text and file metadata.
- **400**: Invalid `repository_id` or `file_id` format.
- **404**: Repository or file not found.
