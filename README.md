# CodeSentinel

**AI-Powered Software Intelligence & Defensive Cybersecurity Platform**

CodeSentinel analyzes software repositories to understand their architecture, detect bugs and security vulnerabilities, trace change impact, recommend contextual fixes, and validate patches before deployment.

> **Current Status:** Phase 1 — Repository Intelligence Engine  
> Phase 1 implements hardened ZIP onboarding, Python file discovery, static AST extraction, NetworkX module dependency graphs, read-only source inspection, and interactive UI exploration.  
> Security scanning (Semgrep), attack-surface mapping, AI reasoning, and automated patch validation belong to Phases 2+ and remain explicitly unavailable.

---

## Architecture Overview

CodeSentinel is structured as a **modular monolith**:

- `backend/` — FastAPI + Pydantic backend separating route handlers (`app/api/`), typed settings (`app/core/`), API contracts (`app/schemas/`), and domain services (`app/services/`):
  - `archive_security.py`: ZIP Slip, symlink, duplicate path, compression ratio, and size/file-count enforcement.
  - `file_discovery.py`: Recursive Python discovery ignoring generated/vendor directories.
  - `python_ast.py`: Pure `ast` extraction of functions, classes, methods, imports, call resolution statuses, and syntax errors.
  - `dependency_graph.py`: NetworkX module dependency graph construction and cycle detection.
  - `repository_store.py` & `repository_service.py`: Local workspace storage and orchestration.
- `frontend/` — React 19 + TypeScript + Vite + Tailwind CSS + React Flow (`@xyflow/react`) application providing repository upload, overview metrics, read-only code structure exploration, and interactive dependency graph visualization.
- `docs/` — Architecture, development plan, API specification, and security design.

See:
- [docs/architecture.md](docs/architecture.md)
- [docs/DEVELOPMENT_PLAN.md](docs/DEVELOPMENT_PLAN.md)
- [docs/API.md](docs/API.md)
- [docs/SECURITY.md](docs/SECURITY.md)

---

## Local Development in WSL2 Debian

### Prerequisites
- WSL2 Debian (Linux filesystem workspace, e.g. `~/NEXI`)
- Python 3.12+ (verified on CPython 3.14.10 via `uv`)
- Node.js 20+ and npm (verified on Node.js v24.18.0, npm 11.16.0)
- Git (if not installed in Debian: `sudo apt update && sudo apt install -y git`)

### 1. Backend

```bash
export PATH="$HOME/.local/bin:$PATH"
cd ~/NEXI/backend
uv venv --python 3.14 .venv --seed
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/python -m uvicorn app.main:app --reload --port 8000
```

Run backend tests:

```bash
cd ~/NEXI/backend
.venv/bin/python -m pytest -v
```

### 2. Frontend

```bash
export PATH="$HOME/.local/bin:$PATH"
cd ~/NEXI/frontend
npm install
npm run dev
```

The Vite dev server runs on port `5173` and proxies `/api` requests to `http://127.0.0.1:8000`.

Type-check and build:

```bash
cd ~/NEXI/frontend
npm run typecheck
npm run build
```
