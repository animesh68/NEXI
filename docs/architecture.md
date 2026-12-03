# CodeSentinel Architecture

## 1. Architectural Style

CodeSentinel follows a **modular monolith** architecture:

- **API Layer (`backend/app/api/`)**: HTTP request/response handling, multipart upload streaming, and Pydantic schema validation. No parsing or graph logic resides in route handlers.
- **Schemas (`backend/app/schemas/`)**: Explicit Pydantic models defining API contracts (`health.py`, `repository.py`).
- **Services (`backend/app/services/`)**:
  - `archive_security.py`: Streams uploads to staging and validates/extracts ZIP archives safely.
  - `file_discovery.py`: Walks extracted sources deterministically without following symlinks and ignores generated/vendor directories.
  - `python_ast.py`: Uses Python's built-in `ast` module to extract classes, functions, methods, imports, calls, and syntax errors without executing uploaded code.
  - `dependency_graph.py`: Builds a `networkx.DiGraph` of module dependencies, classifies internal vs external vs unresolved edges, and detects internal circular imports.
  - `repository_store.py`: Persists extracted source files and analysis JSON (`metadata.json`, `structure.json`, `graph.json`) under `<workspace_root>/repos/<repository_id>/` using strict ID validation.
  - `repository_service.py`: Coordinates ingestion, analysis, and retrieval.
- **Core (`backend/app/core/config.py`)**: Typed `Settings` via `pydantic-settings`.
- **Frontend (`frontend/src/`)**: Typed API client (`src/api/`) separated from modular views (`RepositoriesView`, `OverviewView`, `CodeStructureView`, `DependencyGraphView`, `Sidebar`).

## 2. How Repository Intelligence Works

1. **Upload & Extraction**: `POST /api/v1/repositories/upload` streams the `.zip` archive to a staging file, validates entry metadata (paths, modes, counts, sizes, compression ratios), and extracts into an isolated workspace directory outside `backend/app/`.
2. **File Discovery**: Walks `source/` skipping `.git`, `__pycache__`, `.venv`, `venv`, `node_modules`, `dist`, `build`, `.pytest_cache`, `.mypy_cache`, and `.ruff_cache`. Detects top-level wrapper or `src/` layout for module naming while preserving exact repository-relative paths.
3. **AST Parsing**: Parses each `.py` file with `ast.parse(...)`. Syntax or UTF-8 decode errors are captured per file (`parse_status="syntax_error"`) so one broken file never aborts analysis of the rest of the repository.
4. **Module Dependency Resolution**: Matches `import` and `from` statements (including relative imports) against the discovered internal module set. Only matches belonging to the uploaded repository are marked `internal`; third-party or standard-library imports are marked `external`; broken relative imports are marked `unresolved`.

## 3. Known Limitations of Static Analysis

- **Dynamic Behavior**: Python's dynamic nature means runtime imports (`importlib.import_module`), monkey-patching, dynamic attribute dispatch, and callable variables/subscripts (`items[0]()`) cannot be resolved reliably by AST inspection alone.
- **Call Resolution Scope**: `python_ast.py` resolves direct calls to module-local definitions, explicit `from ... import ...` bindings, Python built-ins, `self.method()` within the defining class, and module-alias attribute calls (`mod.fn()`). Arbitrary `obj.method()` calls are marked `unresolved` rather than guessed; calls in modules with wildcard (`from x import *`) imports are marked `ambiguous`.
- **Module vs Runtime Call Graph**: Phase 1 builds a module-level import dependency graph (not a full inter-procedural call graph or change-impact model).
