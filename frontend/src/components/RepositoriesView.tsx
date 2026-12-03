import { useRef, useState, type ChangeEvent, type DragEvent } from "react";
import {
  AlertCircle,
  CheckCircle2,
  FileArchive,
  FolderGit2,
  Loader2,
  UploadCloud,
} from "lucide-react";
import { uploadRepositoryZip, type RepositorySummary } from "../api/repositories";

interface RepositoriesViewProps {
  repositories: RepositorySummary[];
  selectedRepoId: string | null;
  loadingList: boolean;
  onSelectRepo: (repoId: string) => void;
  onUploadSuccess: (repo: RepositorySummary) => void;
  onOpenOverview: (repoId: string) => void;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function RepositoriesView({
  repositories,
  selectedRepoId,
  loadingList,
  onSelectRepo,
  onUploadSuccess,
  onOpenOverview,
}: RepositoriesViewProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadedRepo, setUploadedRepo] = useState<RepositorySummary | null>(null);

  async function handleFileUpload(file: File) {
    setUploadError(null);
    setUploadedRepo(null);

    if (!file.name.toLowerCase().endsWith(".zip")) {
      setUploadError("Only .zip repository archives are supported.");
      return;
    }
    if (file.size === 0) {
      setUploadError("The selected ZIP file is empty.");
      return;
    }

    setUploading(true);
    setUploadProgress(0);
    try {
      const summary = await uploadRepositoryZip(file, (pct) => {
        setUploadProgress(pct);
      });
      setUploadedRepo(summary);
      onUploadSuccess(summary);
    } catch (err) {
      setUploadError(
        err instanceof Error ? err.message : "Failed to upload and analyze repository.",
      );
    } finally {
      setUploading(false);
    }
  }

  function handleInputChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (file) {
      void handleFileUpload(file);
    }
    event.target.value = "";
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    if (uploading) return;
    const file = event.dataTransfer.files?.[0];
    if (file) {
      void handleFileUpload(file);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-white">Repositories &amp; Onboarding</h2>
        <p className="mt-1 text-xs text-slate-400">
          Upload a Python repository ZIP archive for isolated extraction, AST structure
          extraction, and module dependency analysis. Uploaded code is never executed.
        </p>
      </div>

      <section
        onDragOver={(e) => {
          e.preventDefault();
          if (!uploading) setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
        className={`rounded-xl border-2 border-dashed p-8 text-center transition ${
          dragging
            ? "border-emerald-400 bg-emerald-500/10"
            : "border-slate-700 bg-slate-900/60 hover:border-slate-600"
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".zip,application/zip"
          onChange={handleInputChange}
          className="hidden"
          data-testid="repo-zip-input"
        />

        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-slate-800 text-emerald-400">
          {uploading ? (
            <Loader2 className="h-6 w-6 animate-spin" />
          ) : (
            <UploadCloud className="h-6 w-6" />
          )}
        </div>

        <h3 className="mt-4 text-sm font-semibold text-slate-100">
          {uploading
            ? uploadProgress < 100
              ? `Uploading archive (${uploadProgress}%)...`
              : "Analyzing Python AST & dependency graph..."
            : "Drop a Python repository .zip archive here"}
        </h3>
        <p className="mt-1 text-xs text-slate-400">
          Protected against ZIP Slip traversal, symlinks, archive bombs, and oversized files.
        </p>

        <div className="mt-4">
          <button
            type="button"
            disabled={uploading}
            onClick={() => inputRef.current?.click()}
            className="inline-flex items-center gap-2 rounded-md bg-emerald-500 px-4 py-2 text-xs font-semibold text-slate-950 transition hover:bg-emerald-400 disabled:opacity-50"
          >
            <FileArchive className="h-4 w-4" />
            Choose ZIP Archive
          </button>
        </div>

        {uploading && (
          <div className="mx-auto mt-5 max-w-md">
            <div className="h-2 w-full overflow-hidden rounded-full bg-slate-800">
              <div
                className="h-full bg-emerald-400 transition-all"
                style={{ width: `${uploadProgress}%` }}
              />
            </div>
            <p className="mt-1.5 text-[11px] text-slate-400">
              {uploadProgress < 100
                ? "Transferring archive..."
                : "Running static AST extraction and NetworkX graph analysis..."}
            </p>
          </div>
        )}

        {uploadError && (
          <div className="mx-auto mt-5 flex max-w-xl items-start gap-2.5 rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-left text-xs text-rose-200">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
            <div>
              <p className="font-semibold">Upload rejected or failed</p>
              <p className="mt-0.5 text-rose-300">{uploadError}</p>
            </div>
          </div>
        )}

        {uploadedRepo && (
          <div className="mx-auto mt-5 flex max-w-xl items-center justify-between gap-3 rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-left text-xs text-emerald-200">
            <div className="flex items-start gap-2.5">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
              <div>
                <p className="font-semibold">
                  Analyzed {uploadedRepo.name} ({uploadedRepo.python_file_count} Python files)
                </p>
                <p className="mt-0.5 text-emerald-300/90">
                  {uploadedRepo.function_count} functions · {uploadedRepo.class_count} classes ·{" "}
                  {uploadedRepo.import_count} imports · {uploadedRepo.parse_error_count} parse errors
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => onOpenOverview(uploadedRepo.id)}
              className="shrink-0 rounded-md bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
            >
              Inspect Repository
            </button>
          </div>
        )}
      </section>

      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-200">
            Analyzed Repositories ({repositories.length})
          </h3>
        </div>

        {loadingList ? (
          <p className="text-xs text-slate-400">Loading repositories...</p>
        ) : repositories.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-800 bg-slate-900/40 p-8 text-center">
            <FolderGit2 className="mx-auto h-8 w-8 text-slate-600" />
            <p className="mt-2 text-sm font-medium text-slate-300">
              No repositories analyzed yet
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Upload a Python ZIP archive above to inspect its files, AST symbols, and module
              dependencies.
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {repositories.map((repo) => {
              const isSelected = repo.id === selectedRepoId;
              return (
                <div
                  key={repo.id}
                  className={`rounded-xl border p-4 transition ${
                    isSelected
                      ? "border-emerald-500/50 bg-slate-900"
                      : "border-slate-800 bg-slate-900/60 hover:border-slate-700"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h4 className="text-sm font-semibold text-white">{repo.name}</h4>
                      <p className="text-[11px] font-mono text-slate-400">
                        {repo.archive_filename} · {formatBytes(repo.compressed_size_bytes)}
                      </p>
                    </div>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                        repo.status === "completed"
                          ? "bg-emerald-500/15 text-emerald-300"
                          : "bg-amber-500/15 text-amber-300"
                      }`}
                    >
                      {repo.status === "completed" ? "Completed" : "Completed w/ Errors"}
                    </span>
                  </div>

                  <dl className="mt-3 grid grid-cols-4 gap-2 text-center text-xs">
                    <div className="rounded bg-slate-950/70 p-2">
                      <dt className="text-[10px] text-slate-400">Files</dt>
                      <dd className="font-semibold text-slate-100">{repo.python_file_count}</dd>
                    </div>
                    <div className="rounded bg-slate-950/70 p-2">
                      <dt className="text-[10px] text-slate-400">Functions</dt>
                      <dd className="font-semibold text-slate-100">{repo.function_count}</dd>
                    </div>
                    <div className="rounded bg-slate-950/70 p-2">
                      <dt className="text-[10px] text-slate-400">Classes</dt>
                      <dd className="font-semibold text-slate-100">{repo.class_count}</dd>
                    </div>
                    <div className="rounded bg-slate-950/70 p-2">
                      <dt className="text-[10px] text-slate-400">Errors</dt>
                      <dd className="font-semibold text-slate-100">{repo.parse_error_count}</dd>
                    </div>
                  </dl>

                  <div className="mt-3 flex items-center justify-between gap-2">
                    <span className="text-[11px] text-slate-500">ID: {repo.id}</span>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => onSelectRepo(repo.id)}
                        className="rounded border border-slate-700 px-2.5 py-1 text-xs text-slate-200 hover:bg-slate-800"
                      >
                        Select
                      </button>
                      <button
                        type="button"
                        onClick={() => onOpenOverview(repo.id)}
                        className="rounded bg-slate-800 px-2.5 py-1 text-xs font-medium text-emerald-300 hover:bg-slate-700"
                      >
                        Open Overview
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
