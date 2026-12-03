# CodeSentinel Development Plan

## Phase Roadmap

| Phase | Scope | Status |
| --- | --- | --- |
| Phase 0 | Project foundation: FastAPI + React/TypeScript/Vite skeleton, health API, baseline tests | **Completed** |
| Phase 1 | Repository Intelligence Engine: hardened ZIP upload, Python discovery, AST parsing, NetworkX dependency graph, explorer & graph UI | **Completed (Current)** |
| Phase 2 | Static security vulnerability detection (Semgrep integration) & evidence-backed findings | Planned |
| Phase 3 | Application entry point & attack surface analysis | Planned |
| Phase 4 | Graph-backed change impact analysis | Planned |
| Phase 5 | Provider-independent AI contextual reasoning & human-approved patch proposals | Planned |
| Phase 6 | Isolated Docker patch validation, automated test verification, & reporting dashboard | Planned |

## Phase 1 Deliverables
- Hardened multipart ZIP ingestion (`POST /api/v1/repositories/upload`) with size, count, ratio, symlink, duplicate, and ZIP Slip guards.
- Deterministic Python file discovery and AST parser (`functions`, `classes`, `methods`, `imports`, `calls` with resolution status + evidence, graceful `SyntaxError` recording).
- NetworkX module dependency graph (`internal`, `external`, `unresolved`, circular import detection).
- Read-only source inspection API and UI (`Overview`, `Repositories`, `Code Structure`, `Dependency Graph`).
- Automated Pytest suite and live end-to-end acceptance verification.
