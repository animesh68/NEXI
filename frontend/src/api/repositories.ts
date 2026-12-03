import { apiGet, apiUploadFormData } from "./client";

export type RepositoryStatus = "completed" | "completed_with_errors" | "failed";
export type FileParseStatus = "parsed" | "syntax_error" | "skipped";
export type CallType = "direct" | "attribute" | "dynamic";
export type CallResolutionStatus = "resolved" | "unresolved" | "ambiguous";
export type ImportKind = "import" | "from";
export type ImportResolutionStatus = "internal" | "external" | "unresolved";
export type GraphNodeKind = "internal" | "external" | "unresolved";

export interface ParseErrorInfo {
  message: string;
  line: number | null;
  offset: number | null;
  text: string | null;
}

export interface DiscoveredFile {
  file_id: string;
  relative_path: string;
  module_name: string;
  size_bytes: number;
  line_count: number;
  parse_status: FileParseStatus;
  parse_error: ParseErrorInfo | null;
}

export interface FunctionCallInfo {
  callee_name: string;
  call_type: CallType;
  line: number;
  end_line: number;
  resolution_status: CallResolutionStatus;
  resolved_target: string | null;
  evidence: string;
}

export interface FunctionInfo {
  name: string;
  qualified_name: string;
  file_id: string;
  file_path: string;
  start_line: number;
  end_line: number;
  arguments: string[];
  decorators: string[];
  is_async: boolean;
  parent_class: string | null;
  parent_function: string | null;
  calls: FunctionCallInfo[];
}

export interface ClassInfo {
  name: string;
  qualified_name: string;
  file_id: string;
  file_path: string;
  start_line: number;
  end_line: number;
  bases: string[];
  decorators: string[];
  methods: FunctionInfo[];
}

export interface ImportNameInfo {
  name: string;
  alias: string | null;
}

export interface ImportInfo {
  file_id: string;
  file_path: string;
  line: number;
  end_line: number;
  statement: string;
  kind: ImportKind;
  module: string | null;
  level: number;
  names: ImportNameInfo[];
  resolved_modules: string[];
  is_internal: boolean;
  resolution_status: ImportResolutionStatus;
}

export interface FileParseErrorRecord {
  file_id: string;
  file_path: string;
  error: ParseErrorInfo;
}

export interface RepositorySummary {
  id: string;
  name: string;
  uploaded_at_utc: string;
  status: RepositoryStatus;
  archive_filename: string;
  compressed_size_bytes: number;
  extracted_size_bytes: number;
  total_files_discovered: number;
  python_file_count: number;
  total_lines_of_code: number;
  function_count: number;
  class_count: number;
  import_count: number;
  internal_module_count: number;
  parse_error_count: number;
  circular_dependency_count: number;
}

export interface RepositoryListResponse {
  repositories: RepositorySummary[];
}

export interface RepositoryDetailResponse {
  repository: RepositorySummary;
  limitations: string[];
}

export interface RepositoryStructureResponse {
  repository: RepositorySummary;
  files: DiscoveredFile[];
  functions: FunctionInfo[];
  classes: ClassInfo[];
  imports: ImportInfo[];
  parse_errors: FileParseErrorRecord[];
}

export interface GraphNode {
  id: string;
  label: string;
  kind: GraphNodeKind;
  file_id: string | null;
  file_path: string | null;
  line_count: number;
  function_count: number;
  class_count: number;
  in_cycle: boolean;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  kind: GraphNodeKind;
  imports: string[];
  line_numbers: number[];
  in_cycle: boolean;
}

export interface CircularDependency {
  cycle: string[];
}

export interface DependencyGraphResponse {
  repository_id: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
  internal_module_count: number;
  external_dependency_count: number;
  unresolved_dependency_count: number;
  circular_dependencies: CircularDependency[];
}

export interface RepositoryFileContentResponse {
  repository_id: string;
  file: DiscoveredFile;
  content: string;
}

export function uploadRepositoryZip(
  file: File,
  onProgress?: (percent: number) => void,
): Promise<RepositorySummary> {
  const formData = new FormData();
  formData.append("file", file);
  return apiUploadFormData<RepositorySummary>(
    "/api/v1/repositories/upload",
    formData,
    onProgress,
  );
}

export function fetchRepositories(signal?: AbortSignal): Promise<RepositoryListResponse> {
  return apiGet<RepositoryListResponse>("/api/v1/repositories", signal);
}

export function fetchRepositoryDetail(
  repositoryId: string,
  signal?: AbortSignal,
): Promise<RepositoryDetailResponse> {
  return apiGet<RepositoryDetailResponse>(`/api/v1/repositories/${repositoryId}`, signal);
}

export function fetchRepositoryStructure(
  repositoryId: string,
  signal?: AbortSignal,
): Promise<RepositoryStructureResponse> {
  return apiGet<RepositoryStructureResponse>(
    `/api/v1/repositories/${repositoryId}/structure`,
    signal,
  );
}

export function fetchRepositoryGraph(
  repositoryId: string,
  signal?: AbortSignal,
): Promise<DependencyGraphResponse> {
  return apiGet<DependencyGraphResponse>(
    `/api/v1/repositories/${repositoryId}/graph`,
    signal,
  );
}

export function fetchRepositoryFileContent(
  repositoryId: string,
  fileId: string,
  signal?: AbortSignal,
): Promise<RepositoryFileContentResponse> {
  return apiGet<RepositoryFileContentResponse>(
    `/api/v1/repositories/${repositoryId}/files/${fileId}`,
    signal,
  );
}
