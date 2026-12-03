import {
  AlertTriangle,
  Code2,
  FileCode2,
  GitFork,
  Info,
  RefreshCw,
  UploadCloud,
} from "lucide-react";
import type { HealthResponse } from "../api/health";
import type {
  RepositoryDetailResponse,
  RepositoryStructureResponse,
} from "../api/repositories";
import { CapabilityCard } from "./CapabilityCard";

interface OverviewViewProps {
  health: HealthResponse | null;
  healthError: string | null;
  onRefreshHealth: () => void;
  detail: RepositoryDetailResponse | null;
  structure: RepositoryStructureResponse | null;
  loadingRepo: boolean;
  repoError: string | null;
  onNavigateUpload: () => void;
  onNavigateStructure: () => void;
  onNavigateGraph: () => void;
}

export function OverviewView({
  health,
  healthError,
  onRefreshHealth,
  detail,
  structure,
  loadingRepo,
  repoError,
  onNavigateUpload,
  onNavigateStructure,
  onNavigateGraph,
}: OverviewViewProps) {
  const repo = detail?.repository ?? null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-white">
            {repo ? `Repository Overview: ${repo.name}` : "Platform & Repository Overview"}
          </h2>
          <p className="mt-1 text-xs text-slate-400">
            Deterministic Python AST and module dependency metrics. Security scanning and AI
            remediation remain disabled until later phases.
          </p>
        </div>

        <button
          type="button"
          onClick={onRefreshHealth}
          className="inline-flex items-center gap-1.5 rounded-md border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh Health
        </button>
      </div>

      {loadingRepo && (
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-xs text-slate-400">
          Loading repository intelligence...
        </div>
      )}

      {repoError && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-xs text-rose-200">
          {repoError}
        </div>
      )}

      {!loadingRepo && !repo && (
        <section className="rounded-xl border border-dashed border-slate-800 bg-slate-900/50 p-8 text-center">
          <UploadCloud className="mx-auto h-9 w-9 text-emerald-400" />
          <h3 className="mt-3 text-sm font-semibold text-white">
            No repository selected
          </h3>
          <p className="mt-1 text-xs text-slate-400">
            Upload a Python ZIP archive to inspect real repository metrics, AST structure,
            and module dependencies.
          </p>
          <button
            type="button"
            onClick={onNavigateUpload}
            className="mt-4 inline-flex items-center gap-2 rounded-md bg-emerald-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
          >
            Go to Repository Upload
          </button>
        </section>
      )}

      {repo && detail && (
        <>
          <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-4">
              <div>
                <div className="flex items-center gap-2.5">
                  <h3 className="text-base font-semibold text-white">{repo.name}</h3>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                      repo.status === "completed"
                        ? "bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-500/30"
                        : "bg-amber-500/15 text-amber-300 ring-1 ring-amber-500/30"
                    }`}
                  >
                    {repo.status === "completed"
                      ? "Analysis Complete"
                      : "Completed with Parse Errors"}
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-400">
                  Archive: <span className="font-mono">{repo.archive_filename}</span> ·
                  Uploaded {new Date(repo.uploaded_at_utc).toLocaleString()}
                </p>
              </div>

              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={onNavigateStructure}
                  className="inline-flex items-center gap-1.5 rounded-md border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
                >
                  <Code2 className="h-3.5 w-3.5" />
                  Explore Code Structure
                </button>
                <button
                  type="button"
                  onClick={onNavigateGraph}
                  className="inline-flex items-center gap-1.5 rounded-md bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
                >
                  <GitFork className="h-3.5 w-3.5" />
                  View Dependency Graph
                </button>
              </div>
            </div>

            <dl className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
              {[
                { label: "Python Files", value: repo.python_file_count },
                { label: "Lines of Code", value: repo.total_lines_of_code },
                { label: "Functions", value: repo.function_count },
                { label: "Classes", value: repo.class_count },
                { label: "Imports", value: repo.import_count },
                { label: "Internal Modules", value: repo.internal_module_count },
                { label: "Parse Errors", value: repo.parse_error_count },
                { label: "Circular Imports", value: repo.circular_dependency_count },
              ].map((stat) => (
                <div
                  key={stat.label}
                  className="rounded-lg border border-slate-800 bg-slate-950/60 p-3"
                >
                  <dt className="text-[11px] text-slate-400">{stat.label}</dt>
                  <dd className="mt-1 text-xl font-semibold text-white">{stat.value}</dd>
                </div>
              ))}
            </dl>

            {repo.python_file_count === 0 && (
              <div className="mt-4 flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-950/70 p-3 text-xs text-slate-300">
                <FileCode2 className="h-4 w-4 text-slate-400" />
                <span>
                  This archive contains {repo.total_files_discovered} discovered file(s), but
                  no Python (<code>.py</code>) source files were found.
                </span>
              </div>
            )}
          </section>

          {structure && structure.parse_errors.length > 0 && (
            <section className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-5">
              <div className="flex items-center gap-2 text-amber-300">
                <AlertTriangle className="h-4 w-4" />
                <h3 className="text-sm font-semibold">
                  Recorded Syntax / Parse Errors ({structure.parse_errors.length})
                </h3>
              </div>
              <p className="mt-1 text-xs text-amber-200/80">
                Files with syntax errors were recorded below without halting analysis of the
                remaining repository files.
              </p>
              <ul className="mt-3 space-y-2">
                {structure.parse_errors.map((rec) => (
                  <li
                    key={rec.file_id}
                    className="rounded-lg border border-amber-500/20 bg-slate-950/80 p-3 text-xs"
                  >
                    <div className="font-mono font-semibold text-amber-200">
                      {rec.file_path}
                      {rec.error.line ? `:${rec.error.line}` : ""}
                    </div>
                    <div className="mt-1 text-slate-300">{rec.error.message}</div>
                  </li>
                ))}
              </ul>
            </section>
          )}

          <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">
            <div className="flex items-center gap-2 text-slate-200">
              <Info className="h-4 w-4 text-sky-400" />
              <h3 className="text-sm font-semibold">Static Analysis Scope &amp; Limitations</h3>
            </div>
            <ul className="mt-2.5 list-disc space-y-1 pl-5 text-xs text-slate-400">
              {detail.limitations.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </section>
        </>
      )}

      <section className="space-y-3 rounded-xl border border-slate-800 bg-slate-900/40 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold text-slate-200">
              Platform Capabilities &amp; Health
            </h3>
            <p className="text-xs text-slate-400">
              {health
                ? `${health.service} v${health.version} · ${health.current_phase}`
                : healthError ?? "Checking backend status..."}
            </p>
          </div>
          {health && (
            <span className="rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-xs font-medium text-emerald-300">
              Backend: {health.status.toUpperCase()}
            </span>
          )}
        </div>

        {health && (
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {health.capabilities.map((cap) => (
              <CapabilityCard key={cap.id} capability={cap} />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
