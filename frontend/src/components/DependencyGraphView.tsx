import { useEffect, useMemo, useState } from "react";
import {
  Background,
  Controls,
  MarkerType,
  MiniMap,
  Panel,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
  type Edge,
  type Node,
} from "@xyflow/react";
import { AlertTriangle, Code2, GitFork, Maximize2 } from "lucide-react";
import type { DependencyGraphResponse, GraphNode } from "../api/repositories";

interface DependencyGraphViewProps {
  repositoryId: string | null;
  graph: DependencyGraphResponse | null;
  loading: boolean;
  error: string | null;
  onInspectFile: (fileId: string) => void;
}

function layoutGraphElements(
  graphData: DependencyGraphResponse,
  showExternal: boolean,
): { nodes: Node[]; edges: Edge[] } {
  const visibleBackendNodes = showExternal
    ? graphData.nodes
    : graphData.nodes.filter((n) => n.kind === "internal");

  const visibleIds = new Set(visibleBackendNodes.map((n) => n.id));
  const internalNodes = visibleBackendNodes.filter((n) => n.kind === "internal");
  const externalNodes = visibleBackendNodes.filter((n) => n.kind !== "internal");

  const internalCols = Math.max(1, Math.ceil(Math.sqrt(internalNodes.length)));
  const nodes: Node[] = [];

  internalNodes.forEach((node, idx) => {
    const col = idx % internalCols;
    const row = Math.floor(idx / internalCols);
    nodes.push({
      id: node.id,
      position: { x: col * 260, y: row * 130 },
      data: {
        label: (
          <div className="text-left">
            <div className="flex items-center justify-between gap-2">
              <span className="truncate font-mono text-xs font-semibold text-slate-100">
                {node.label}
              </span>
              {node.in_cycle && (
                <span className="rounded bg-rose-500/20 px-1 text-[9px] font-semibold text-rose-300">
                  Cycle
                </span>
              )}
            </div>
            <div className="mt-1 text-[10px] text-slate-400">
              {node.line_count} LOC · {node.function_count} fn · {node.class_count} cls
            </div>
          </div>
        ),
      },
      style: {
        width: 220,
        borderRadius: 10,
        padding: 10,
        background: "#0f172a",
        color: "#f8fafc",
        border: node.in_cycle ? "2px solid #f43f5e" : "1.5px solid #10b981",
      },
    });
  });

  const externalStartX = internalCols * 260 + 80;
  externalNodes.forEach((node, idx) => {
    const isUnresolved = node.kind === "unresolved";
    nodes.push({
      id: node.id,
      position: { x: externalStartX, y: idx * 95 },
      data: {
        label: (
          <div className="text-left">
            <div className="truncate font-mono text-xs font-medium text-slate-200">
              {node.label}
            </div>
            <div className="mt-0.5 text-[10px] text-slate-400">
              {isUnresolved ? "Unresolved relative import" : "External dependency"}
            </div>
          </div>
        ),
      },
      style: {
        width: 200,
        borderRadius: 10,
        padding: 8,
        background: "#020617",
        color: "#cbd5e1",
        border: isUnresolved ? "1.5px dashed #f59e0b" : "1.5px dashed #38bdf8",
      },
    });
  });

  const edges: Edge[] = graphData.edges
    .filter((e) => visibleIds.has(e.source) && visibleIds.has(e.target))
    .map((e) => {
      const stroke = e.in_cycle
        ? "#f43f5e"
        : e.kind === "internal"
          ? "#34d399"
          : e.kind === "unresolved"
            ? "#f59e0b"
            : "#38bdf8";

      return {
        id: e.id,
        source: e.source,
        target: e.target,
        animated: e.in_cycle,
        label: e.imports.length > 1 ? `${e.imports.length} imports` : undefined,
        style: {
          stroke,
          strokeWidth: e.in_cycle ? 2.2 : 1.5,
          strokeDasharray: e.kind === "internal" ? undefined : "5 4",
        },
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: stroke,
        },
      };
    });

  return { nodes, edges };
}

function DependencyGraphCanvas({
  graph,
  onInspectFile,
}: {
  graph: DependencyGraphResponse;
  onInspectFile: (fileId: string) => void;
}) {
  const { fitView } = useReactFlow();
  const [showExternal, setShowExternal] = useState(true);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);

  const { nodes, edges } = useMemo(
    () => layoutGraphElements(graph, showExternal),
    [graph, showExternal],
  );

  useEffect(() => {
    setSelectedNodeId(null);
    const timer = window.setTimeout(() => {
      void fitView({ padding: 0.2 });
    }, 50);
    return () => window.clearTimeout(timer);
  }, [graph, showExternal, fitView]);

  const selectedNode: GraphNode | null = useMemo(
    () => graph.nodes.find((n) => n.id === selectedNodeId) ?? null,
    [graph.nodes, selectedNodeId],
  );

  const outgoingEdges = useMemo(
    () => (selectedNode ? graph.edges.filter((e) => e.source === selectedNode.id) : []),
    [graph.edges, selectedNode],
  );

  const incomingEdges = useMemo(
    () => (selectedNode ? graph.edges.filter((e) => e.target === selectedNode.id) : []),
    [graph.edges, selectedNode],
  );

  if (graph.nodes.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-slate-800 bg-slate-900/50 p-10 text-center text-xs text-slate-400">
        No Python modules were discovered in this repository, so no dependency graph exists.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {graph.edges.length === 0 && (
        <div className="rounded-lg border border-slate-800 bg-slate-900/70 p-3 text-xs text-slate-300">
          This repository contains {graph.internal_module_count} internal Python module(s)
          with no import edges between modules or external packages.
        </div>
      )}

      {graph.circular_dependencies.length > 0 && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
          <div className="flex items-center gap-2 font-semibold">
            <AlertTriangle className="h-4 w-4 text-rose-400" />
            Circular Internal Imports Detected ({graph.circular_dependencies.length})
          </div>
          <ul className="mt-1.5 space-y-1 font-mono text-[11px] text-rose-200/90">
            {graph.circular_dependencies.map((cyc, idx) => (
              <li key={idx}>
                {cyc.cycle.join(" -> ")} -&gt; {cyc.cycle[0]}
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="h-[34rem] overflow-hidden rounded-xl border border-slate-800 bg-slate-950 lg:col-span-8">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            onNodeClick={(_, node) => setSelectedNodeId(node.id)}
            fitView
            minZoom={0.2}
            maxZoom={2}
            proOptions={{ hideAttribution: true }}
          >
            <Background color="#1e293b" gap={20} />
            <Controls />
            <MiniMap
              nodeColor={(n) =>
                String(n.id).startsWith("external:")
                  ? "#38bdf8"
                  : String(n.id).startsWith("unresolved:")
                    ? "#f59e0b"
                    : "#10b981"
              }
              maskColor="rgba(2, 6, 23, 0.8)"
              style={{ backgroundColor: "#0f172a" }}
            />
            <Panel position="top-left">
              <div className="flex flex-wrap items-center gap-2 rounded-lg border border-slate-700 bg-slate-900/90 px-3 py-2 text-xs text-slate-200 shadow">
                <button
                  type="button"
                  onClick={() => void fitView({ padding: 0.2, duration: 250 })}
                  className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2 py-1 text-[11px] hover:bg-slate-700"
                >
                  <Maximize2 className="h-3 w-3" />
                  Fit View
                </button>
                <label className="flex cursor-pointer items-center gap-1.5 text-[11px] text-slate-300">
                  <input
                    type="checkbox"
                    checked={showExternal}
                    onChange={(e) => setShowExternal(e.target.checked)}
                    className="rounded border-slate-700"
                  />
                  Show external &amp; unresolved ({graph.external_dependency_count + graph.unresolved_dependency_count})
                </label>
              </div>
            </Panel>
            <Panel position="bottom-left">
              <div className="flex flex-wrap items-center gap-3 rounded-lg border border-slate-800 bg-slate-900/90 px-3 py-1.5 text-[11px] text-slate-300">
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-sm border border-emerald-400 bg-slate-900" />
                  Internal
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-sm border border-rose-500 bg-slate-900" />
                  Cycle
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-sm border border-dashed border-sky-400 bg-slate-950" />
                  External
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-sm border border-dashed border-amber-400 bg-slate-950" />
                  Unresolved
                </span>
              </div>
            </Panel>
          </ReactFlow>
        </div>

        {/* Selected Module Details */}
        <aside className="rounded-xl border border-slate-800 bg-slate-900/60 p-4 lg:col-span-4">
          <div className="flex items-center gap-2 border-b border-slate-800 pb-3">
            <GitFork className="h-4 w-4 text-emerald-400" />
            <h3 className="text-sm font-semibold text-white">Module Inspector</h3>
          </div>

          {!selectedNode ? (
            <p className="mt-4 text-xs text-slate-400">
              Click any module node in the graph to inspect its file metadata, outgoing
              imports, and incoming dependents.
            </p>
          ) : (
            <div className="mt-4 space-y-4 text-xs">
              <div>
                <div className="font-mono text-sm font-semibold text-white">
                  {selectedNode.label}
                </div>
                <div className="mt-1 flex flex-wrap gap-1.5">
                  <span className="rounded bg-slate-800 px-2 py-0.5 text-[11px] uppercase text-slate-300">
                    {selectedNode.kind}
                  </span>
                  {selectedNode.in_cycle && (
                    <span className="rounded bg-rose-500/20 px-2 py-0.5 text-[11px] text-rose-300">
                      In Circular Import
                    </span>
                  )}
                </div>
                {selectedNode.file_path && (
                  <p className="mt-2 font-mono text-[11px] text-slate-400">
                    File: {selectedNode.file_path}
                  </p>
                )}
              </div>

              {selectedNode.file_id && (
                <button
                  type="button"
                  onClick={() => onInspectFile(selectedNode.file_id!)}
                  className="inline-flex items-center gap-1.5 rounded-md bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
                >
                  <Code2 className="h-3.5 w-3.5" />
                  Open in Code Structure
                </button>
              )}

              <div>
                <h4 className="font-semibold text-slate-200">
                  Imports ({outgoingEdges.length})
                </h4>
                {outgoingEdges.length === 0 ? (
                  <p className="mt-1 text-slate-500">No outgoing imports.</p>
                ) : (
                  <ul className="mt-1.5 space-y-1.5">
                    {outgoingEdges.map((edge) => (
                      <li
                        key={edge.id}
                        className="rounded border border-slate-800 bg-slate-950/70 p-2"
                      >
                        <div className="font-mono text-emerald-300">{edge.target}</div>
                        <div className="mt-0.5 font-mono text-[10px] text-slate-400">
                          {edge.imports.join(" · ")} (L{edge.line_numbers.join(", ")})
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div>
                <h4 className="font-semibold text-slate-200">
                  Imported By ({incomingEdges.length})
                </h4>
                {incomingEdges.length === 0 ? (
                  <p className="mt-1 text-slate-500">No internal modules import this node.</p>
                ) : (
                  <ul className="mt-1.5 space-y-1.5">
                    {incomingEdges.map((edge) => (
                      <li
                        key={edge.id}
                        className="rounded border border-slate-800 bg-slate-950/70 p-2"
                      >
                        <div className="font-mono text-sky-300">{edge.source}</div>
                        <div className="mt-0.5 font-mono text-[10px] text-slate-400">
                          {edge.imports.join(" · ")}
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}

export function DependencyGraphView({
  repositoryId,
  graph,
  loading,
  error,
  onInspectFile,
}: DependencyGraphViewProps) {
  if (!repositoryId) {
    return (
      <div className="rounded-xl border border-dashed border-slate-800 bg-slate-900/50 p-10 text-center text-xs text-slate-400">
        Select or upload a repository first to inspect its module dependency graph.
      </div>
    );
  }

  if (loading) {
    return (
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-8 text-xs text-slate-400">
        Loading module dependency graph...
      </div>
    );
  }

  if (error || !graph) {
    return (
      <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-xs text-rose-200">
        {error ?? "Dependency graph is unavailable."}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-lg font-semibold text-white">Module Dependency Graph</h2>
        <p className="text-xs text-slate-400">
          Generated deterministically with NetworkX from static Python import statements.
          Internal modules: {graph.internal_module_count} · External:{" "}
          {graph.external_dependency_count} · Unresolved:{" "}
          {graph.unresolved_dependency_count}.
        </p>
      </div>

      <ReactFlowProvider>
        <DependencyGraphCanvas graph={graph} onInspectFile={onInspectFile} />
      </ReactFlowProvider>
    </div>
  );
}
