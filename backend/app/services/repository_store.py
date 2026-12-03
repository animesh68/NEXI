"""Lightweight local JSON storage and path-safe retrieval for analyzed repositories."""

from pathlib import Path
import re
import shutil

from app.core.config import Settings
from app.schemas.repository import (
    DependencyGraphResponse,
    DiscoveredFile,
    RepositoryFileContentResponse,
    RepositoryFilesResponse,
    RepositoryStructureResponse,
    RepositorySummary,
)

_REPO_ID_RE = re.compile(r"^[a-f0-9]{12,32}$")
_FILE_ID_RE = re.compile(r"^[a-f0-9]{16}$")


class RepositoryStoreError(Exception):
    """Raised when a repository or file lookup is invalid or missing."""

    def __init__(self, detail: str, status_code: int = 404) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def validate_repository_id(repository_id: str) -> str:
    """Validate repository_id format to prevent path manipulation."""
    if not _REPO_ID_RE.fullmatch(repository_id):
        raise RepositoryStoreError("Invalid repository identifier format.", status_code=400)
    return repository_id


def validate_file_id(file_id: str) -> str:
    """Validate file_id format to prevent path manipulation."""
    if not _FILE_ID_RE.fullmatch(file_id):
        raise RepositoryStoreError("Invalid file identifier format.", status_code=400)
    return file_id


class RepositoryStore:
    """Persists and retrieves repository metadata, AST structure, graphs, and source files."""

    def __init__(self, settings: Settings) -> None:
        self.workspace_root = settings.workspace_root.resolve()
        self.repos_root = self.workspace_root / "repos"
        self.staging_root = self.workspace_root / "staging"

    def ensure_roots(self) -> None:
        """Create workspace storage directories if they do not exist."""
        self.repos_root.mkdir(parents=True, exist_ok=True)
        self.staging_root.mkdir(parents=True, exist_ok=True)

    def repo_dir(self, repository_id: str) -> Path:
        """Return the resolved directory for a validated repository ID."""
        safe_id = validate_repository_id(repository_id)
        target = (self.repos_root / safe_id).resolve()
        if not target.is_relative_to(self.repos_root):
            raise RepositoryStoreError("Invalid repository workspace path.", status_code=400)
        return target

    def source_dir(self, repository_id: str) -> Path:
        """Return the extracted source directory for a repository."""
        return self.repo_dir(repository_id) / "source"

    def save_analysis(
        self,
        summary: RepositorySummary,
        structure: RepositoryStructureResponse,
        graph: DependencyGraphResponse,
    ) -> None:
        """Persist repository summary, extracted AST structure, and dependency graph JSON."""
        repo_path = self.repo_dir(summary.id)
        repo_path.mkdir(parents=True, exist_ok=True)

        (repo_path / "metadata.json").write_text(
            summary.model_dump_json(indent=2),
            encoding="utf-8",
        )
        (repo_path / "structure.json").write_text(
            structure.model_dump_json(indent=2),
            encoding="utf-8",
        )
        (repo_path / "graph.json").write_text(
            graph.model_dump_json(indent=2),
            encoding="utf-8",
        )

    def cleanup_repository(self, repository_id: str) -> None:
        """Remove a repository workspace directory after a failed ingestion."""
        if _REPO_ID_RE.fullmatch(repository_id):
            target = (self.repos_root / repository_id).resolve()
            if target.is_relative_to(self.repos_root):
                shutil.rmtree(target, ignore_errors=True)

    def list_repositories(self) -> list[RepositorySummary]:
        """List all persisted repositories sorted newest first."""
        if not self.repos_root.exists():
            return []

        summaries: list[RepositorySummary] = []
        for entry in self.repos_root.iterdir():
            if not entry.is_dir() or not _REPO_ID_RE.fullmatch(entry.name):
                continue
            meta_file = entry / "metadata.json"
            if not meta_file.is_file():
                continue
            try:
                summaries.append(
                    RepositorySummary.model_validate_json(
                        meta_file.read_text(encoding="utf-8")
                    )
                )
            except Exception:
                continue

        summaries.sort(key=lambda item: item.uploaded_at_utc, reverse=True)
        return summaries

    def get_summary(self, repository_id: str) -> RepositorySummary:
        """Load repository summary metadata."""
        meta_file = self.repo_dir(repository_id) / "metadata.json"
        if not meta_file.is_file():
            raise RepositoryStoreError(
                f"Repository '{repository_id}' was not found.",
                status_code=404,
            )
        return RepositorySummary.model_validate_json(meta_file.read_text(encoding="utf-8"))

    def get_structure(self, repository_id: str) -> RepositoryStructureResponse:
        """Load extracted AST structure for a repository."""
        structure_file = self.repo_dir(repository_id) / "structure.json"
        if not structure_file.is_file():
            raise RepositoryStoreError(
                f"Repository '{repository_id}' was not found.",
                status_code=404,
            )
        return RepositoryStructureResponse.model_validate_json(
            structure_file.read_text(encoding="utf-8")
        )

    def get_graph(self, repository_id: str) -> DependencyGraphResponse:
        """Load module dependency graph for a repository."""
        graph_file = self.repo_dir(repository_id) / "graph.json"
        if not graph_file.is_file():
            raise RepositoryStoreError(
                f"Repository '{repository_id}' was not found.",
                status_code=404,
            )
        return DependencyGraphResponse.model_validate_json(
            graph_file.read_text(encoding="utf-8")
        )

    def get_files(self, repository_id: str) -> RepositoryFilesResponse:
        """Return discovered Python files for a repository."""
        structure = self.get_structure(repository_id)
        return RepositoryFilesResponse(repository_id=repository_id, files=structure.files)

    def get_file_content(
        self,
        repository_id: str,
        file_id: str,
    ) -> RepositoryFileContentResponse:
        """Safely retrieve read-only source content for a file belonging to the repository."""
        safe_file_id = validate_file_id(file_id)
        structure = self.get_structure(repository_id)
        file_meta: DiscoveredFile | None = next(
            (item for item in structure.files if item.file_id == safe_file_id),
            None,
        )
        if file_meta is None:
            raise RepositoryStoreError(
                f"File '{safe_file_id}' was not found in repository '{repository_id}'.",
                status_code=404,
            )

        src_root = self.source_dir(repository_id).resolve()
        candidate = (src_root / file_meta.relative_path).resolve()
        if not candidate.is_relative_to(src_root) or candidate.is_symlink() or not candidate.is_file():
            raise RepositoryStoreError(
                "Requested source file is unavailable or outside repository boundaries.",
                status_code=404,
            )

        content = candidate.read_text(encoding="utf-8", errors="replace")
        return RepositoryFileContentResponse(
            repository_id=repository_id,
            file=file_meta,
            content=content,
        )
