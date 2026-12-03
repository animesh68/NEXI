# CodeSentinel Security Architecture (Phase 1)

CodeSentinel treats every uploaded repository as **untrusted input**.

## 1. Archive Upload & Extraction Controls (`archive_security.py`)

- **Upload streaming & size limit**: Uploads are streamed in 64 KB chunks to a staging file and aborted immediately with HTTP `413` if compressed size exceeds `max_upload_bytes` (default: 10 MB).
- **ZIP Slip / path traversal prevention**: Every `ZipInfo` filename is checked for null bytes, leading `/` or `\`, Windows drive prefixes (`C:`), and `.` or `..` segments. Before opening any destination file, `(dest_root / rel_path).resolve().is_relative_to(dest_root)` is enforced.
- **Symlink & special-file rejection**: Unix `external_attr` file-type bits are inspected (`stat.S_IFMT`); symbolic links (`S_IFLNK`) and special files (FIFO, device, socket) are rejected with HTTP `400`.
- **Duplicate path rejection**: Entries normalizing to the same repository-relative path are rejected rather than silently overwriting earlier files.
- **ZIP bomb & resource exhaustion guards**:
  - `max_file_count` (default: 2000 entries) bounds directory/file creation.
  - `max_compression_ratio` (default: 100.0x above 64 KB) flags high-ratio payloads before extraction.
  - `max_extracted_bytes` (default: 50 MB) is enforced against **both** declared ZIP headers and actual decompressed byte counts streamed during extraction.
- **Workspace isolation & atomic cleanup**: Repositories are extracted into `<workspace_root>/repos/<repository_id>/source` outside `backend/app/`. Any validation or extraction error removes the staging zip and repository directory.

## 2. Static-Only Analysis (Zero Code Execution)

- Uploaded Python files are parsed solely with Python's built-in `ast.parse(...)`.
- CodeSentinel **never** imports (`importlib`), executes (`exec`/`eval`), installs (`pip`), or invokes subprocesses on uploaded repository files, `setup.py`, `pyproject.toml`, or scripts.
- Individual files larger than `max_source_file_bytes` (default: 1 MB) are skipped safely without interrupting analysis.

## 3. API & Path Exposure Controls

- `repository_id` (`^[a-f0-9]{12,32}$`) and `file_id` (`^[a-f0-9]{16}$`) are strictly validated before any filesystem lookup.
- File content retrieval (`GET /api/v1/repositories/{repository_id}/files/{file_id}`) resolves `file_id` strictly from validated repository metadata and re-verifies `candidate.resolve().is_relative_to(source_root)` and `not candidate.is_symlink()`.
- Absolute host filesystem paths are never returned in API payloads or error messages.
- Frontend source inspection renders text read-only inside React JSX (`<span>` / `<pre>`), never executing or injecting raw HTML.
