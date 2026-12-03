"""Repository onboarding and Python static intelligence orchestration service."""

from datetime import datetime, timezone
from pathlib import Path
import re
from typing import BinaryIO
import uuid

from app.core.config import Settings
from app.schemas.repository import (
    ClassInfo,
    DependencyGraphResponse,
    DiscoveredFile,
    FileParseErrorRecord,
    FunctionInfo,
    ImportInfo,
    RepositoryDetailResponse,
    RepositoryFileContentResponse,
    RepositoryFilesResponse,
    RepositoryListResponse,
    RepositoryStatus,
    RepositoryStructureResponse,
    RepositorySummary,
)
from app.services.archive_security import (
    ArchiveSecurityError,
    extract_zip_safely,
    stream_upload_to_tempfile,
)
from app.services.dependency_graph import build_dependency_graph
from app.services.file_discovery import discover_python_files
from app.services.python_ast import ParsedFileResult, parse_python_file
from app.services.repository_store import RepositoryStore

STATIC_ANALYSIS_LIMITATIONS: tuple[str, ...] = (
    "Python static AST analysis cannot resolve dynamic calls, monkey-patched symbols, or runtime reflection.",
    "Attribute calls (object.method()) remain marked unresolved unless the receiver is 'self' or a statically imported module.",
    "Internal dependency edges reflect static import statements only; dynamic importlib imports are not traced.",
    "Security scanning, attack-surface analysis, and AI remediation are planned for Phases 2+ and are unavailable in Phase 1.",
)

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _derive_repository_name(filename: str | None) -> str:
    """Derive a clean display name from an uploaded archive filename."""
    base = Path(filename or "repository.zip").name
    if base.lower().endswith(".zip"):
        base = base[:-4]
    cleaned = _SAFE_NAME_RE.sub("-", base).strip(".-_")
    return cleaned or "uploaded-repository"


class RepositoryService:
    """Coordinates secure upload ingestion, Python AST analysis, and metadata retrieval."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.store = RepositoryStore(settings)

    def ingest_zip_upload(
        self,
        filename: str | None,
        upload_stream: BinaryIO,
    ) -> RepositorySummary:
        """Validate, safely extract, and analyze an uploaded Python repository ZIP archive."""
        if filename and not filename.lower().endswith(".zip"):
            raise ArchiveSecurityError("Only .zip repository archives are supported.")

        self.store.ensure_roots()
        repository_id = uuid.uuid4().hex[:16]
        temp_zip = self.store.staging_root / f"{repository_id}.zip"
        source_dir = self.store.source_dir(repository_id)

        try:
            compressed_bytes = stream_upload_to_tempfile(
                upload_stream=upload_stream,
                temp_zip_path=temp_zip,
                max_upload_bytes=self.settings.max_upload_bytes,
            )
            archive_meta = extract_zip_safely(
                zip_path=temp_zip,
                destination_dir=source_dir,
                settings=self.settings,
                compressed_size_bytes=compressed_bytes,
            )
        except Exception:
            self.store.cleanup_repository(repository_id)
            raise
        finally:
            temp_zip.unlink(missing_ok=True)

        try:
            discovery = discover_python_files(source_dir)
            parsed_results: list[ParsedFileResult] = [
                parse_python_file(py_file, self.settings)
                for py_file in discovery.python_files
            ]

            graph = build_dependency_graph(
                repository_id=repository_id,
                discovered_files=discovery.python_files,
                parsed_results=parsed_results,
            )

            files: list[DiscoveredFile] = []
            functions: list[FunctionInfo] = []
            classes: list[ClassInfo] = []
            imports: list[ImportInfo] = []
            parse_errors: list[FileParseErrorRecord] = []

            for parsed in parsed_results:
                files.append(parsed.file)
                functions.extend(parsed.functions)
                classes.extend(parsed.classes)
                imports.extend(parsed.imports)
                if parsed.parse_error is not None:
                    parse_errors.append(parsed.parse_error)

            status: RepositoryStatus = (
                "completed_with_errors" if parse_errors else "completed"
            )
            total_loc = sum(f.line_count for f in files)

            summary = RepositorySummary(
                id=repository_id,
                name=_derive_repository_name(filename),
                uploaded_at_utc=datetime.now(timezone.utc).isoformat(),
                status=status,
                archive_filename=Path(filename or "repository.zip").name,
                compressed_size_bytes=archive_meta.compressed_size_bytes,
                extracted_size_bytes=archive_meta.extracted_size_bytes,
                total_files_discovered=discovery.total_files_discovered,
                python_file_count=len(files),
                total_lines_of_code=total_loc,
                function_count=len(functions),
                class_count=len(classes),
                import_count=len(imports),
                internal_module_count=graph.internal_module_count,
                parse_error_count=len(parse_errors),
                circular_dependency_count=len(graph.circular_dependencies),
            )

            structure = RepositoryStructureResponse(
                repository=summary,
                files=files,
                functions=functions,
                classes=classes,
                imports=imports,
                parse_errors=parse_errors,
            )
            self.store.save_analysis(summary=summary, structure=structure, graph=graph)
            return summary
        except Exception:
            self.store.cleanup_repository(repository_id)
            raise

    def list_repositories(self) -> RepositoryListResponse:
        """Return all analyzed repositories."""
        return RepositoryListResponse(repositories=self.store.list_repositories())

    def get_repository(self, repository_id: str) -> RepositoryDetailResponse:
        """Return repository metadata and static analysis limitations."""
        summary = self.store.get_summary(repository_id)
        return RepositoryDetailResponse(
            repository=summary,
            limitations=list(STATIC_ANALYSIS_LIMITATIONS),
        )

    def get_structure(self, repository_id: str) -> RepositoryStructureResponse:
        """Return extracted AST structure for a repository."""
        return self.store.get_structure(repository_id)

    def get_graph(self, repository_id: str) -> DependencyGraphResponse:
        """Return module dependency graph for a repository."""
        return self.store.get_graph(repository_id)

    def list_files(self, repository_id: str) -> RepositoryFilesResponse:
        """Return discovered Python files for a repository."""
        return self.store.get_files(repository_id)

    def get_file_content(
        self,
        repository_id: str,
        file_id: str,
    ) -> RepositoryFileContentResponse:
        """Return read-only source content for a repository file."""
        return self.store.get_file_content(repository_id, file_id)
