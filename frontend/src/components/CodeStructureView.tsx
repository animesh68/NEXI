import { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  Box,
  Code2,
  FileCode,
  Import as ImportIcon,
  Lock,
  Search,
} from "lucide-react";
import {
  fetchRepositoryFileContent,
  type DiscoveredFile,
  type RepositoryStructureResponse,
} from "../api/repositories";

interface CodeStructureViewProps {
  repositoryId: string | null;
  structure: RepositoryStructureResponse | null;
  loading: boolean;
  error: string | null;
  requestedFileId: string | null;
  onClearRequestedFile: () => void;
}

type StructureTab = "functions" | "classes" | "imports" | "errors";

export function CodeStructureView({
  repositoryId,
  structure,
  loading,
  error,
  requestedFileId,
  onClearRequestedFile,
}: CodeStructureViewProps) {
  const [selectedFileId, setSelectedFileId] = useState<string | null>(null);
  const [fileFilter, setFileFilter] = useState("");
  const [activeTab, setActiveTab] = useState<StructureTab>("functions");
  const [scopeToSelectedFile, setScopeToSelectedFile] = useState(false);
  const [highlightRange, setHighlightRange] = useState<{
    start: number;
    end: number;
  } | null>(null);

  const [sourceContent, setSourceContent] = useState<string | null>(null);
  const [sourceLoading, setSourceLoading] = useState(false);
  const [sourceError, setSourceError] = useState<string | null>(null);

  const lineRefs = useRef<Record<number, HTMLDivElement | null>>({});

  useEffect(() => {
    if (!structure) {
      setSelectedFileId(null);
      return;
    }
    if (requestedFileId) {
      const matched = structure.files.find((f) => f.file_id === requestedFileId);
      if (matched) {
        setSelectedFileId(matched.file_id);
        setHighlightRange(null);
        onClearRequestedFile();
        return;
      }
    }
    setSelectedFileId((prev) => {
      if (prev && structure.files.some((f) => f.file_id === prev)) {
        return prev;
      }
      return structure.files[0]?.file_id ?? null;
    });
  }, [structure, requestedFileId, onClearRequestedFile]);

  useEffect(() => {
    if (!repositoryId || !selectedFileId) {
      setSourceContent(null);
      return;
    }
    const controller = new AbortController();
    setSourceLoading(true);
    setSourceError(null);
    void fetchRepositoryFileContent(repositoryId, selectedFileId, controller.signal)
      .then((res) => {
        setSourceContent(res.content);
      })
      .catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setSourceError(err instanceof Error ? err.message : "Failed to load source file.");
        setSourceContent(null);
      })
      .finally(() => {
        setSourceLoading(false);
      });

    return () => controller.abort();
  }, [repositoryId, selectedFileId]);

  useEffect(() => {
    if (highlightRange && sourceContent !== null) {
      const targetEl = lineRefs.current[highlightRange.start];
      targetEl?.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }, [highlightRange, sourceContent]);

  const filteredFiles = useMemo(() => {
    if (!structure) return [];
    const q = fileFilter.trim().toLowerCase();
    if (!q) return structure.files;
    return structure.files.filter(
      (f) =>
        f.relative_path.toLowerCase().includes(q) ||
        f.module_name.toLowerCase().includes(q),
    );
  }, [structure, fileFilter]);

  const selectedFile: DiscoveredFile | null = useMemo(() => {
    if (!structure || !selectedFileId) return null;
    return structure.files.find((f) => f.file_id === selectedFileId) ?? null;
  }, [structure, selectedFileId]);

  const visibleFunctions = useMemo(() => {
    if (!structure) return [];
    return scopeToSelectedFile && selectedFileId
      ? structure.functions.filter((f) => f.file_id === selectedFileId)
      : structure.functions;
  }, [structure, scopeToSelectedFile, selectedFileId]);

  const visibleClasses = useMemo(() => {
    if (!structure) return [];
    return scopeToSelectedFile && selectedFileId
      ? structure.classes.filter((c) => c.file_id === selectedFileId)
      : structure.classes;
  }, [structure, scopeToSelectedFile, selectedFileId]);

  const visibleImports = useMemo(() => {
    if (!structure) return [];
    return scopeToSelectedFile && selectedFileId
      ? structure.imports.filter((i) => i.file_id === selectedFileId)
      : structure.imports;
  }, [structure, scopeToSelectedFile, selectedFileId]);

  function jumpToSource(fileId: string, startLine: number, endLine?: number) {
    setSelectedFileId(fileId);
    setHighlightRange({ start: startLine, end: endLine ?? startLine });
  }

  if (!repositoryId) {
    return (
      <div className="rounded-xl border border-dashed border-slate-800 bg-slate-900/50 p-10 text-center text-xs text-slate-400">
        Select or upload a repository first to explore its code structure.
      </div>
    );
  }

  if (loading) {
    return (
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-8 text-xs text-slate-400">
        Loading extracted Python structure...
      </div>
    );
  }

  if (error || !structure) {
    return (
      <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-xs text-rose-200">
        {error ?? "Structure data is unavailable."}
      </div>
    );
  }

  if (structure.files.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-slate-800 bg-slate-900/50 p-10 text-center text-xs text-slate-400">
        No Python source files were discovered in this repository.
      </div>
    );
  }

  const lines = sourceContent !== null ? sourceContent.split(/\r?\n/) : [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold text-white">Code Structure Explorer</h2>
          <p className="text-xs text-slate-400">
            Browse discovered Python files, read-only source code, functions, classes,
            imports, and static call resolution evidence.
          </p>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-700 bg-slate-900 px-3 py-1 text-[11px] text-slate-300">
          <Lock className="h-3 w-3 text-emerald-400" />
          Read-Only Source Inspection
        </span>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* File Tree */}
        <section className="flex flex-col rounded-xl border border-slate-800 bg-slate-900/60 lg:col-span-3">
          <div className="border-b border-slate-800 p-3">
            <div className="relative">
              <Search className="pointer-events-none absolute top-2.5 left-2.5 h-3.5 w-3.5 text-slate-500" />
              <input
                type="text"
                value={fileFilter}
                onChange={(e) => setFileFilter(e.target.value)}
                placeholder="Filter Python files..."
                className="w-full rounded-md border border-slate-700 bg-slate-950 py-1.5 pr-2.5 pl-8 text-xs text-slate-100 placeholder:text-slate-500 focus:border-emerald-500 focus:outline-none"
              />
            </div>
          </div>

          <ul className="max-h-[34rem] flex-1 divide-y divide-slate-800/60 overflow-y-auto p-1.5">
            {filteredFiles.map((file) => {
              const active = file.file_id === selectedFileId;
              return (
                <li key={file.file_id}>
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedFileId(file.file_id);
                      setHighlightRange(null);
                    }}
                    className={`flex w-full items-start justify-between gap-2 rounded-lg px-2.5 py-2 text-left text-xs transition ${
                      active
                        ? "bg-emerald-500/15 text-emerald-200"
                        : "text-slate-300 hover:bg-slate-800/70"
                    }`}
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5 font-mono text-[11px]">
                        <FileCode className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                        <span className="truncate">{file.relative_path}</span>
                      </div>
                      <div className="mt-0.5 truncate pl-5 text-[10px] text-slate-500">
                        {file.module_name} · {file.line_count} lines
                      </div>
                    </div>
                    {file.parse_status === "syntax_error" && (
                      <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
                    )}
                  </button>
                </li>
              );
            })}
          </ul>
        </section>

        {/* Source Viewer + Extracted Symbols */}
        <div className="space-y-4 lg:col-span-9">
          {/* Read-only Source Code Viewer */}
          <section className="overflow-hidden rounded-xl border border-slate-800 bg-slate-900/60">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 bg-slate-900 px-4 py-2.5 text-xs">
              <div className="font-mono text-slate-200">
                {selectedFile ? selectedFile.relative_path : "Select a file"}
              </div>
              {selectedFile && (
                <div className="flex items-center gap-3 text-[11px] text-slate-400">
                  <span>Module: {selectedFile.module_name}</span>
                  <span>{selectedFile.line_count} lines</span>
                  <span
                    className={`rounded px-1.5 py-0.5 font-medium ${
                      selectedFile.parse_status === "parsed"
                        ? "bg-emerald-500/15 text-emerald-300"
                        : "bg-amber-500/15 text-amber-300"
                    }`}
                  >
                    {selectedFile.parse_status}
                  </span>
                </div>
              )}
            </div>

            {selectedFile?.parse_error && (
              <div className="border-b border-amber-500/30 bg-amber-500/10 px-4 py-2 text-xs text-amber-200">
                Syntax error
                {selectedFile.parse_error.line ? ` at line ${selectedFile.parse_error.line}` : ""}
                : {selectedFile.parse_error.message}
              </div>
            )}

            <div className="max-h-80 overflow-auto bg-slate-950 font-mono text-xs">
              {sourceLoading && (
                <p className="p-4 text-slate-400">Loading source code...</p>
              )}
              {sourceError && (
                <p className="p-4 text-rose-300">{sourceError}</p>
              )}
              {!sourceLoading && !sourceError && sourceContent !== null && (
                <div className="min-w-max py-2">
                  {lines.map((lineText, idx) => {
                    const lineNumber = idx + 1;
                    const highlighted =
                      highlightRange !== null &&
                      lineNumber >= highlightRange.start &&
                      lineNumber <= highlightRange.end;
                    return (
                      <div
                        key={lineNumber}
                        ref={(el) => {
                          lineRefs.current[lineNumber] = el;
                        }}
                        className={`flex px-3 leading-5 ${
                          highlighted ? "bg-emerald-500/15" : "hover:bg-slate-900/80"
                        }`}
                      >
                        <span className="w-11 shrink-0 select-none pr-3 text-right text-slate-600">
                          {lineNumber}
                        </span>
                        <span className="whitespace-pre text-slate-200">
                          {lineText || " "}
                        </span>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </section>

          {/* Extracted AST Details */}
          <section className="rounded-xl border border-slate-800 bg-slate-900/60">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 px-4 py-2.5">
              <div className="flex flex-wrap gap-1.5">
                {(
                  [
                    {
                      id: "functions",
                      label: `Functions (${visibleFunctions.length})`,
                      icon: Code2,
                    },
                    {
                      id: "classes",
                      label: `Classes (${visibleClasses.length})`,
                      icon: Box,
                    },
                    {
                      id: "imports",
                      label: `Imports (${visibleImports.length})`,
                      icon: ImportIcon,
                    },
                    {
                      id: "errors",
                      label: `Parse Errors (${structure.parse_errors.length})`,
                      icon: AlertTriangle,
                    },
                  ] as const
                ).map((tab) => {
                  const Icon = tab.icon;
                  return (
                    <button
                      key={tab.id}
                      type="button"
                      onClick={() => setActiveTab(tab.id)}
                      className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition ${
                        activeTab === tab.id
                          ? "bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-500/30"
                          : "text-slate-400 hover:bg-slate-800 hover:text-slate-200"
                      }`}
                    >
                      <Icon className="h-3.5 w-3.5" />
                      {tab.label}
                    </button>
                  );
                })}
              </div>

              <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-400">
                <input
                  type="checkbox"
                  checked={scopeToSelectedFile}
                  onChange={(e) => setScopeToSelectedFile(e.target.checked)}
                  className="rounded border-slate-700 bg-slate-950"
                />
                Filter to selected file
              </label>
            </div>

            <div className="max-h-96 overflow-y-auto p-4 text-xs">
              {activeTab === "functions" && (
                <div className="space-y-2.5">
                  {visibleFunctions.length === 0 ? (
                    <p className="text-slate-500">No functions extracted in this scope.</p>
                  ) : (
                    visibleFunctions.map((fn) => (
                      <div
                        key={`${fn.file_id}:${fn.qualified_name}:${fn.start_line}`}
                        className="rounded-lg border border-slate-800 bg-slate-950/60 p-3"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <button
                            type="button"
                            onClick={() =>
                              jumpToSource(fn.file_id, fn.start_line, fn.end_line)
                            }
                            className="text-left font-mono font-semibold text-emerald-300 hover:underline"
                          >
                            {fn.is_async ? "async " : ""}
                            {fn.qualified_name}({fn.arguments.join(", ")})
                          </button>
                          <span className="font-mono text-[11px] text-slate-400">
                            {fn.file_path}:{fn.start_line}-{fn.end_line}
                          </span>
                        </div>

                        {(fn.decorators.length > 0 || fn.parent_class || fn.parent_function) && (
                          <div className="mt-1.5 flex flex-wrap gap-1.5 text-[11px] text-slate-400">
                            {fn.parent_class && (
                              <span className="rounded bg-slate-800 px-1.5 py-0.5">
                                class: {fn.parent_class}
                              </span>
                            )}
                            {fn.parent_function && (
                              <span className="rounded bg-slate-800 px-1.5 py-0.5">
                                nested in: {fn.parent_function}
                              </span>
                            )}
                            {fn.decorators.map((dec) => (
                              <span
                                key={dec}
                                className="rounded bg-sky-500/10 px-1.5 py-0.5 font-mono text-sky-300"
                              >
                                @{dec}
                              </span>
                            ))}
                          </div>
                        )}

                        {fn.calls.length > 0 && (
                          <div className="mt-2 border-t border-slate-800/80 pt-2">
                            <div className="text-[11px] font-medium text-slate-400">
                              Calls inside function ({fn.calls.length}):
                            </div>
                            <ul className="mt-1 space-y-1">
                              {fn.calls.map((call, i) => (
                                <li
                                  key={`${call.callee_name}:${call.line}:${i}`}
                                  className="flex flex-wrap items-center justify-between gap-2 text-[11px]"
                                >
                                  <span className="font-mono text-slate-200">
                                    L{call.line}: {call.callee_name}()
                                    {call.resolved_target ? ` -> ${call.resolved_target}` : ""}
                                  </span>
                                  <span
                                    title={call.evidence}
                                    className={`rounded px-1.5 py-0.5 font-medium ${
                                      call.resolution_status === "resolved"
                                        ? "bg-emerald-500/15 text-emerald-300"
                                        : call.resolution_status === "ambiguous"
                                          ? "bg-amber-500/15 text-amber-300"
                                          : "bg-slate-800 text-slate-300"
                                    }`}
                                  >
                                    {call.resolution_status}
                                  </span>
                                </li>
                              ))}
                            </ul>
                          </div>
                        )}
                      </div>
                    ))
                  )}
                </div>
              )}

              {activeTab === "classes" && (
                <div className="space-y-2.5">
                  {visibleClasses.length === 0 ? (
                    <p className="text-slate-500">No classes extracted in this scope.</p>
                  ) : (
                    visibleClasses.map((cls) => (
                      <div
                        key={`${cls.file_id}:${cls.qualified_name}:${cls.start_line}`}
                        className="rounded-lg border border-slate-800 bg-slate-950/60 p-3"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <button
                            type="button"
                            onClick={() =>
                              jumpToSource(cls.file_id, cls.start_line, cls.end_line)
                            }
                            className="font-mono font-semibold text-sky-300 hover:underline"
                          >
                            class {cls.name}
                            {cls.bases.length > 0 ? `(${cls.bases.join(", ")})` : ""}
                          </button>
                          <span className="font-mono text-[11px] text-slate-400">
                            {cls.file_path}:{cls.start_line}-{cls.end_line}
                          </span>
                        </div>
                        {cls.decorators.length > 0 && (
                          <div className="mt-1 flex flex-wrap gap-1.5">
                            {cls.decorators.map((dec) => (
                              <span
                                key={dec}
                                className="rounded bg-sky-500/10 px-1.5 py-0.5 font-mono text-[11px] text-sky-300"
                              >
                                @{dec}
                              </span>
                            ))}
                          </div>
                        )}
                        <div className="mt-2 text-[11px] text-slate-400">
                          Methods ({cls.methods.length}):{" "}
                          {cls.methods.length === 0
                            ? "none"
                            : cls.methods.map((m) => m.name).join(", ")}
                        </div>
                      </div>
                    ))
                  )}
                </div>
              )}

              {activeTab === "imports" && (
                <div className="space-y-2">
                  {visibleImports.length === 0 ? (
                    <p className="text-slate-500">No imports extracted in this scope.</p>
                  ) : (
                    visibleImports.map((imp, idx) => (
                      <div
                        key={`${imp.file_id}:${imp.line}:${idx}`}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-950/60 p-2.5"
                      >
                        <button
                          type="button"
                          onClick={() => jumpToSource(imp.file_id, imp.line, imp.end_line)}
                          className="text-left font-mono text-slate-200 hover:text-emerald-300 hover:underline"
                        >
                          {imp.statement}
                        </button>
                        <div className="flex items-center gap-2 text-[11px]">
                          <span className="font-mono text-slate-500">
                            {imp.file_path}:{imp.line}
                          </span>
                          <span
                            className={`rounded px-1.5 py-0.5 font-medium ${
                              imp.resolution_status === "internal"
                                ? "bg-emerald-500/15 text-emerald-300"
                                : imp.resolution_status === "external"
                                  ? "bg-sky-500/15 text-sky-300"
                                  : "bg-amber-500/15 text-amber-300"
                            }`}
                          >
                            {imp.resolution_status}
                          </span>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              )}

              {activeTab === "errors" && (
                <div className="space-y-2">
                  {structure.parse_errors.length === 0 ? (
                    <p className="text-emerald-300">
                      No syntax or parse errors detected across Python files.
                    </p>
                  ) : (
                    structure.parse_errors.map((rec) => (
                      <div
                        key={rec.file_id}
                        className="rounded-lg border border-amber-500/30 bg-amber-500/5 p-3"
                      >
                        <button
                          type="button"
                          onClick={() =>
                            jumpToSource(rec.file_id, rec.error.line ?? 1)
                          }
                          className="font-mono font-semibold text-amber-300 hover:underline"
                        >
                          {rec.file_path}
                          {rec.error.line ? `:${rec.error.line}` : ""}
                        </button>
                        <p className="mt-1 text-slate-300">{rec.error.message}</p>
                      </div>
                    ))
                  )}
                </div>
              )}
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
