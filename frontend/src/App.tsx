import { useCallback, useEffect, useState } from "react";
import { fetchHealth, type HealthResponse } from "./api/health";
import {
  fetchRepositories,
  fetchRepositoryDetail,
  fetchRepositoryGraph,
  fetchRepositoryStructure,
  type DependencyGraphResponse,
  type RepositoryDetailResponse,
  type RepositoryStructureResponse,
  type RepositorySummary,
} from "./api/repositories";
import { CodeStructureView } from "./components/CodeStructureView";
import { DependencyGraphView } from "./components/DependencyGraphView";
import { OverviewView } from "./components/OverviewView";
import { RepositoriesView } from "./components/RepositoriesView";
import { Sidebar, type NavSection } from "./components/Sidebar";

export function App() {
  const [activeSection, setActiveSection] = useState<NavSection>("repositories");

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);

  const [repositories, setRepositories] = useState<RepositorySummary[]>([]);
  const [loadingRepos, setLoadingRepos] = useState(true);
  const [selectedRepoId, setSelectedRepoId] = useState<string | null>(null);

  const [repoDetail, setRepoDetail] = useState<RepositoryDetailResponse | null>(null);
  const [repoStructure, setRepoStructure] = useState<RepositoryStructureResponse | null>(
    null,
  );
  const [repoGraph, setRepoGraph] = useState<DependencyGraphResponse | null>(null);
  const [loadingRepoData, setLoadingRepoData] = useState(false);
  const [repoDataError, setRepoDataError] = useState<string | null>(null);

  const [requestedFileId, setRequestedFileId] = useState<string | null>(null);

  const loadHealth = useCallback(async (signal?: AbortSignal) => {
    setHealthError(null);
    try {
      const data = await fetchHealth(signal);
      setHealth(data);
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") return;
      setHealthError(
        err instanceof Error ? err.message : "Failed to reach CodeSentinel backend.",
      );
      setHealth(null);
    }
  }, []);

  const loadRepositories = useCallback(async (signal?: AbortSignal) => {
    setLoadingRepos(true);
    try {
      const res = await fetchRepositories(signal);
      setRepositories(res.repositories);
      setSelectedRepoId((prev) => {
        if (prev && res.repositories.some((r) => r.id === prev)) {
          return prev;
        }
        return res.repositories[0]?.id ?? null;
      });
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") return;
    } finally {
      setLoadingRepos(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void loadHealth(controller.signal);
    void loadRepositories(controller.signal);
    return () => controller.abort();
  }, [loadHealth, loadRepositories]);

  useEffect(() => {
    if (!selectedRepoId) {
      setRepoDetail(null);
      setRepoStructure(null);
      setRepoGraph(null);
      return;
    }

    const controller = new AbortController();
    setLoadingRepoData(true);
    setRepoDataError(null);

    void Promise.all([
      fetchRepositoryDetail(selectedRepoId, controller.signal),
      fetchRepositoryStructure(selectedRepoId, controller.signal),
      fetchRepositoryGraph(selectedRepoId, controller.signal),
    ])
      .then(([detail, structure, graph]) => {
        setRepoDetail(detail);
        setRepoStructure(structure);
        setRepoGraph(graph);
      })
      .catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setRepoDataError(
          err instanceof Error ? err.message : "Failed to load repository analysis.",
        );
      })
      .finally(() => {
        setLoadingRepoData(false);
      });

    return () => controller.abort();
  }, [selectedRepoId]);

  const handleUploadSuccess = useCallback((summary: RepositorySummary) => {
    setRepositories((prev) => [summary, ...prev.filter((r) => r.id !== summary.id)]);
    setSelectedRepoId(summary.id);
  }, []);

  const handleClearRequestedFile = useCallback(() => {
    setRequestedFileId(null);
  }, []);

  return (
    <div className="flex min-h-screen flex-col bg-slate-950 text-slate-100 md:flex-row">
      <Sidebar
        activeSection={activeSection}
        onSelectSection={setActiveSection}
        repositories={repositories}
        selectedRepoId={selectedRepoId}
        onSelectRepo={(id) => setSelectedRepoId(id)}
        backendHealthy={health ? true : healthError ? false : null}
      />

      <main className="min-w-0 flex-1 overflow-y-auto p-6">
        <div className="mx-auto max-w-6xl">
          {activeSection === "repositories" && (
            <RepositoriesView
              repositories={repositories}
              selectedRepoId={selectedRepoId}
              loadingList={loadingRepos}
              onSelectRepo={(id) => setSelectedRepoId(id)}
              onUploadSuccess={handleUploadSuccess}
              onOpenOverview={(id) => {
                setSelectedRepoId(id);
                setActiveSection("overview");
              }}
            />
          )}

          {activeSection === "overview" && (
            <OverviewView
              health={health}
              healthError={healthError}
              onRefreshHealth={() => void loadHealth()}
              detail={repoDetail}
              structure={repoStructure}
              loadingRepo={loadingRepoData}
              repoError={repoDataError}
              onNavigateUpload={() => setActiveSection("repositories")}
              onNavigateStructure={() => setActiveSection("structure")}
              onNavigateGraph={() => setActiveSection("graph")}
            />
          )}

          {activeSection === "structure" && (
            <CodeStructureView
              repositoryId={selectedRepoId}
              structure={repoStructure}
              loading={loadingRepoData}
              error={repoDataError}
              requestedFileId={requestedFileId}
              onClearRequestedFile={handleClearRequestedFile}
            />
          )}

          {activeSection === "graph" && (
            <DependencyGraphView
              repositoryId={selectedRepoId}
              graph={repoGraph}
              loading={loadingRepoData}
              error={repoDataError}
              onInspectFile={(fileId) => {
                setRequestedFileId(fileId);
                setActiveSection("structure");
              }}
            />
          )}
        </div>
      </main>
    </div>
  );
}

export default App;
