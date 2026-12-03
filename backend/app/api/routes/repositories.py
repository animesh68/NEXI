"""Repository onboarding, AST structure, dependency graph, and source inspection routes."""

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status

from app.core.config import Settings, get_settings
from app.schemas.repository import (
    DependencyGraphResponse,
    RepositoryDetailResponse,
    RepositoryFileContentResponse,
    RepositoryFilesResponse,
    RepositoryListResponse,
    RepositoryStructureResponse,
    RepositorySummary,
)
from app.services.archive_security import ArchiveSecurityError
from app.services.repository_service import RepositoryService
from app.services.repository_store import RepositoryStoreError

router = APIRouter(prefix="/repositories", tags=["repositories"])


def get_repository_service(request: Request) -> RepositoryService:
    """Construct RepositoryService using request-bound application settings."""
    settings: Settings = getattr(request.app.state, "settings", None) or get_settings()
    return RepositoryService(settings)


@router.post(
    "/upload",
    response_model=RepositorySummary,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and analyze a Python repository ZIP archive",
)
def upload_repository(
    file: UploadFile = File(...),
    service: RepositoryService = Depends(get_repository_service),
) -> RepositorySummary:
    """Safely extract and statically analyze an uploaded Python repository ZIP archive."""
    try:
        return service.ingest_zip_upload(
            filename=file.filename,
            upload_stream=file.file,
        )
    except ArchiveSecurityError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    finally:
        file.file.close()


@router.get(
    "",
    response_model=RepositoryListResponse,
    summary="List analyzed repositories",
)
def list_repositories(
    service: RepositoryService = Depends(get_repository_service),
) -> RepositoryListResponse:
    """List all uploaded and analyzed repositories."""
    return service.list_repositories()


@router.get(
    "/{repository_id}",
    response_model=RepositoryDetailResponse,
    summary="Get repository metadata and analysis summary",
)
def get_repository(
    repository_id: str,
    service: RepositoryService = Depends(get_repository_service),
) -> RepositoryDetailResponse:
    """Retrieve repository metadata and static analysis limitations."""
    try:
        return service.get_repository(repository_id)
    except RepositoryStoreError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.get(
    "/{repository_id}/structure",
    response_model=RepositoryStructureResponse,
    summary="Get extracted Python AST structure for a repository",
)
def get_repository_structure(
    repository_id: str,
    service: RepositoryService = Depends(get_repository_service),
) -> RepositoryStructureResponse:
    """Retrieve discovered files, functions, classes, imports, and parse errors."""
    try:
        return service.get_structure(repository_id)
    except RepositoryStoreError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.get(
    "/{repository_id}/graph",
    response_model=DependencyGraphResponse,
    summary="Get module dependency graph for a repository",
)
def get_repository_graph(
    repository_id: str,
    service: RepositoryService = Depends(get_repository_service),
) -> DependencyGraphResponse:
    """Retrieve the NetworkX-generated module import dependency graph."""
    try:
        return service.get_graph(repository_id)
    except RepositoryStoreError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.get(
    "/{repository_id}/files",
    response_model=RepositoryFilesResponse,
    summary="List discovered Python files in a repository",
)
def list_repository_files(
    repository_id: str,
    service: RepositoryService = Depends(get_repository_service),
) -> RepositoryFilesResponse:
    """Retrieve discovered Python files with metadata and parse statuses."""
    try:
        return service.list_files(repository_id)
    except RepositoryStoreError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.get(
    "/{repository_id}/files/{file_id}",
    response_model=RepositoryFileContentResponse,
    summary="Inspect read-only Python source code for a file",
)
def get_repository_file_content(
    repository_id: str,
    file_id: str,
    service: RepositoryService = Depends(get_repository_service),
) -> RepositoryFileContentResponse:
    """Retrieve read-only source code for a validated file inside a repository."""
    try:
        return service.get_file_content(repository_id, file_id)
    except RepositoryStoreError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
