import {
  Activity,
  Code2,
  FolderGit2,
  GitFork,
  Lock,
  ShieldAlert,
  ShieldCheck,
  Target,
  Wrench,
  FileBarChart2,
} from "lucide-react";
import type { RepositorySummary } from "../api/repositories";

export type NavSection = "overview" | "repositories" | "structure" | "graph";

interface SidebarProps {
  activeSection: NavSection;
  onSelectSection: (section: NavSection) => void;
  repositories: RepositorySummary[];
  selectedRepoId: string | null;
  onSelectRepo: (repoId: string) => void;
  backendHealthy: boolean | null;
}

const ACTIVE_NAV_ITEMS: Array<{
  id: NavSection;
  label: string;
  icon: typeof Activity;
}> = [
  { id: "overview", label: "Overview", icon: Activity },
  { id: "repositories", label: "Repositories", icon: FolderGit2 },
  { id: "structure", label: "Code Structure", icon: Code2 },
  { id: "graph", label: "Dependency Graph", icon: GitFork },
];

const PLANNED_ITEMS: Array<{ label: string; phase: string; icon: typeof ShieldAlert }> = [
  { label: "Vulnerabilities", phase: "Phase 2+", icon: ShieldAlert },
  { label: "Attack Surface", phase: "Phase 3", icon: Target },
  { label: "Remediation", phase: "Phase 5", icon: Wrench },
  { label: "Security Reports", phase: "Phase 6", icon: FileBarChart2 },
];

export function Sidebar({
  activeSection,
  onSelectSection,
  repositories,
  selectedRepoId,
  onSelectRepo,
  backendHealthy,
}: SidebarProps) {
  return (
    <aside className="flex w-full shrink-0 flex-col border-b border-slate-800 bg-slate-900/80 md:w-64 md:border-r md:border-b-0">
      <div className="flex items-center gap-3 border-b border-slate-800 px-4 py-4">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-emerald-500/15 text-emerald-400 ring-1 ring-emerald-500/30">
          <ShieldCheck className="h-5 w-5" />
        </div>
        <div className="min-w-0">
          <div className="truncate text-sm font-semibold tracking-tight text-white">
            CodeSentinel
          </div>
          <div className="truncate text-[11px] text-slate-400">
            Phase 1 · Repo Intelligence
          </div>
        </div>
      </div>

      <div className="border-b border-slate-800 px-4 py-3">
        <label
          htmlFor="active-repo-select"
          className="block text-[11px] font-medium uppercase tracking-wider text-slate-400"
        >
          Active Repository
        </label>
        {repositories.length > 0 ? (
          <select
            id="active-repo-select"
            value={selectedRepoId ?? ""}
            onChange={(e) => onSelectRepo(e.target.value)}
            className="mt-1.5 w-full rounded-md border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-100 focus:border-emerald-500 focus:outline-none"
          >
            {repositories.map((repo) => (
              <option key={repo.id} value={repo.id}>
                {repo.name} ({repo.python_file_count} py)
              </option>
            ))}
          </select>
        ) : (
          <p className="mt-1.5 text-xs text-slate-500">No repositories uploaded yet</p>
        )}
      </div>

      <nav className="flex-1 space-y-5 px-3 py-4">
        <div>
          <div className="px-2 text-[11px] font-medium uppercase tracking-wider text-slate-500">
            Workspace
          </div>
          <ul className="mt-1.5 space-y-1">
            {ACTIVE_NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const isActive = activeSection === item.id;
              return (
                <li key={item.id}>
                  <button
                    type="button"
                    onClick={() => onSelectSection(item.id)}
                    className={`flex w-full items-center gap-2.5 rounded-md px-2.5 py-2 text-left text-xs font-medium transition ${
                      isActive
                        ? "bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-500/30"
                        : "text-slate-300 hover:bg-slate-800/80 hover:text-white"
                    }`}
                  >
                    <Icon className="h-4 w-4 shrink-0" />
                    <span>{item.label}</span>
                  </button>
                </li>
              );
            })}
          </ul>
        </div>

        <div>
          <div className="px-2 text-[11px] font-medium uppercase tracking-wider text-slate-500">
            Planned Modules
          </div>
          <ul className="mt-1.5 space-y-1">
            {PLANNED_ITEMS.map((item) => {
              const Icon = item.icon;
              return (
                <li key={item.label}>
                  <div
                    title={`${item.label} is unavailable in Phase 1 (${item.phase})`}
                    className="flex items-center justify-between rounded-md px-2.5 py-1.5 text-xs text-slate-500"
                  >
                    <span className="flex items-center gap-2.5">
                      <Icon className="h-3.5 w-3.5 shrink-0 opacity-60" />
                      <span>{item.label}</span>
                    </span>
                    <span className="inline-flex items-center gap-1 rounded bg-slate-800/90 px-1.5 py-0.5 text-[10px] text-slate-400">
                      <Lock className="h-2.5 w-2.5" />
                      {item.phase}
                    </span>
                  </div>
                </li>
              );
            })}
          </ul>
        </div>
      </nav>

      <div className="border-t border-slate-800 px-4 py-3 text-xs">
        <div className="flex items-center gap-2 text-slate-400">
          <span
            className={`h-2 w-2 rounded-full ${
              backendHealthy === true
                ? "bg-emerald-400"
                : backendHealthy === false
                  ? "bg-rose-400"
                  : "bg-slate-500"
            }`}
          />
          <span>
            {backendHealthy === true
              ? "API Connected"
              : backendHealthy === false
                ? "API Offline"
                : "Checking API..."}
          </span>
        </div>
      </div>
    </aside>
  );
}
