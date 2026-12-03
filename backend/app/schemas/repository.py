"""Pydantic schemas for Phase 1 repository intelligence endpoints."""

from typing import Literal

from pydantic import BaseModel, Field

RepositoryStatus = Literal["completed", "completed_with_errors", "failed"]
FileParseStatus = Literal["parsed", "syntax_error", "skipped"]
CallType = Literal["direct", "attribute", "dynamic"]
CallResolutionStatus = Literal["resolved", "unresolved", "ambiguous"]
ImportKind = Literal["import", "from"]
ImportResolutionStatus = Literal["internal", "external", "unresolved"]
GraphNodeKind = Literal["internal", "external", "unresolved"]


class ParseErrorInfo(BaseModel):
    """Details of a syntax or decoding error encountered while parsing a file."""

    message: str
    line: int | None = None
    offset: int | None = None
    text: str | None = None


class DiscoveredFile(BaseModel):
    """Metadata for a discovered Python file inside an uploaded repository."""

    file_id: str
    relative_path: str
    module_name: str
    size_bytes: int
    line_count: int
    parse_status: FileParseStatus
    parse_error: ParseErrorInfo | None = None


class FunctionCallInfo(BaseModel):
    """Static representation of a call expression inside a function or method."""

    callee_name: str
    call_type: CallType
    line: int
    end_line: int
    resolution_status: CallResolutionStatus
    resolved_target: str | None = None
    evidence: str


class FunctionInfo(BaseModel):
    """Static metadata extracted from a Python function or async function definition."""

    name: str
    qualified_name: str
    file_id: str
    file_path: str
    start_line: int
    end_line: int
    arguments: list[str]
    decorators: list[str]
    is_async: bool
    parent_class: str | None = None
    parent_function: str | None = None
    calls: list[FunctionCallInfo] = Field(default_factory=list)


class ClassInfo(BaseModel):
    """Static metadata extracted from a Python class definition."""

    name: str
    qualified_name: str
    file_id: str
    file_path: str
    start_line: int
    end_line: int
    bases: list[str]
    decorators: list[str]
    methods: list[FunctionInfo] = Field(default_factory=list)


class ImportNameInfo(BaseModel):
    """Imported symbol or module alias entry within an import statement."""

    name: str
    alias: str | None = None


class ImportInfo(BaseModel):
    """Static metadata extracted from an import or from-import statement."""

    file_id: str
    file_path: str
    line: int
    end_line: int
    statement: str
    kind: ImportKind
    module: str | None = None
    level: int = 0
    names: list[ImportNameInfo]
    resolved_modules: list[str] = Field(default_factory=list)
    is_internal: bool = False
    resolution_status: ImportResolutionStatus = "unresolved"


class FileParseErrorRecord(BaseModel):
    """Summary record linking a parse error to its repository-relative file."""

    file_id: str
    file_path: str
    error: ParseErrorInfo


class RepositorySummary(BaseModel):
    """High-level repository metadata and deterministic analysis counts."""

    id: str
    name: str
    uploaded_at_utc: str
    status: RepositoryStatus
    archive_filename: str
    compressed_size_bytes: int
    extracted_size_bytes: int
    total_files_discovered: int
    python_file_count: int
    total_lines_of_code: int
    function_count: int
    class_count: int
    import_count: int
    internal_module_count: int
    parse_error_count: int
    circular_dependency_count: int


class RepositoryListResponse(BaseModel):
    """List of analyzed repositories."""

    repositories: list[RepositorySummary]


class RepositoryDetailResponse(BaseModel):
    """Detailed repository summary alongside explicit static-analysis limitations."""

    repository: RepositorySummary
    limitations: list[str]


class RepositoryStructureResponse(BaseModel):
    """Complete extracted Python structural intelligence for a repository."""

    repository: RepositorySummary
    files: list[DiscoveredFile]
    functions: list[FunctionInfo]
    classes: list[ClassInfo]
    imports: list[ImportInfo]
    parse_errors: list[FileParseErrorRecord]


class GraphNode(BaseModel):
    """Node in the module dependency graph."""

    id: str
    label: str
    kind: GraphNodeKind
    file_id: str | None = None
    file_path: str | None = None
    line_count: int = 0
    function_count: int = 0
    class_count: int = 0
    in_cycle: bool = False


class GraphEdge(BaseModel):
    """Directed import dependency edge between two modules."""

    id: str
    source: str
    target: str
    kind: GraphNodeKind
    imports: list[str]
    line_numbers: list[int]
    in_cycle: bool = False


class CircularDependency(BaseModel):
    """Cycle of internal modules importing one another."""

    cycle: list[str]


class DependencyGraphResponse(BaseModel):
    """Frontend-friendly JSON representation of the NetworkX module dependency graph."""

    repository_id: str
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    internal_module_count: int
    external_dependency_count: int
    unresolved_dependency_count: int
    circular_dependencies: list[CircularDependency]


class RepositoryFilesResponse(BaseModel):
    """List of Python files discovered in a repository."""

    repository_id: str
    files: list[DiscoveredFile]


class RepositoryFileContentResponse(BaseModel):
    """Read-only source content for a single Python file in a repository."""

    repository_id: str
    file: DiscoveredFile
    content: str
