"""NetworkX module dependency graph builder and cycle detector."""

from collections import defaultdict

import networkx as nx

from app.schemas.repository import (
    CircularDependency,
    DependencyGraphResponse,
    GraphEdge,
    GraphNode,
    GraphNodeKind,
    ImportInfo,
)
from app.services.file_discovery import DiscoveredPythonFile
from app.services.python_ast import ParsedFileResult

_MAX_CYCLES_TO_REPORT = 50


def _current_package_parts(file: DiscoveredPythonFile) -> list[str]:
    """Return the package hierarchy parts for resolving relative imports."""
    if file.module_name == "__init__":
        return []
    parts = file.module_name.split(".")
    if file.is_package_init:
        return parts
    return parts[:-1]


def _resolve_relative_base(
    file: DiscoveredPythonFile,
    level: int,
    module: str | None,
) -> tuple[str | None, bool]:
    """Resolve a relative import against the importing module's package. Returns (target, escaped)."""
    pkg_parts = _current_package_parts(file)
    ascend_count = level - 1
    if ascend_count > len(pkg_parts):
        return None, True

    base_parts = pkg_parts[: len(pkg_parts) - ascend_count]
    if module:
        base_parts.extend(module.split("."))
    return ".".join(base_parts), False


def _match_internal_module(candidate: str, internal_modules: set[str]) -> str | None:
    """Match an exact module name or parent internal package if candidate refers to a submodule/symbol."""
    if not candidate:
        return None
    if candidate in internal_modules:
        return candidate
    parts = candidate.split(".")
    while len(parts) > 1:
        parts.pop()
        prefix = ".".join(parts)
        if prefix in internal_modules:
            return prefix
    return None


def _classify_import(
    imp: ImportInfo,
    source_file: DiscoveredPythonFile,
    internal_modules: set[str],
) -> list[tuple[str, str, GraphNodeKind]]:
    """
    Resolve an import statement into (target_node_id, label, kind) entries.
    Only marks dependencies as internal when they match a discovered module in the repository.
    """
    results: list[tuple[str, str, GraphNodeKind]] = []

    if imp.kind == "import":
        for name_info in imp.names:
            mod = name_info.name
            matched = _match_internal_module(mod, internal_modules)
            if matched is not None:
                results.append((matched, matched, "internal"))
            else:
                ext_id = f"external:{mod}"
                results.append((ext_id, mod, "external"))
        return results

    # 'from ... import ...'
    if imp.level > 0:
        resolved_base, escaped = _resolve_relative_base(source_file, imp.level, imp.module)
        if escaped:
            label = f"{'.' * imp.level}{imp.module or ''}"
            return [(f"unresolved:{label}", label, "unresolved")]

        matched_targets: list[str] = []
        # Check if any imported symbol is itself an internal submodule (e.g. `from . import helpers`)
        for name_info in imp.names:
            if name_info.name == "*":
                continue
            sub_candidate = f"{resolved_base}.{name_info.name}" if resolved_base else name_info.name
            if sub_candidate in internal_modules:
                matched_targets.append(sub_candidate)

        if matched_targets:
            for target in sorted(set(matched_targets)):
                results.append((target, target, "internal"))
            return results

        if resolved_base and resolved_base in internal_modules:
            return [(resolved_base, resolved_base, "internal")]

        label = resolved_base or f"{'.' * imp.level}{imp.module or ''}"
        return [(f"unresolved:{label}", label, "unresolved")]

    # Absolute 'from X import ...'
    base_mod = imp.module or ""
    matched_submodules: list[str] = []
    for name_info in imp.names:
        if name_info.name == "*":
            continue
        sub_candidate = f"{base_mod}.{name_info.name}" if base_mod else name_info.name
        if sub_candidate in internal_modules:
            matched_submodules.append(sub_candidate)

    if matched_submodules:
        for target in sorted(set(matched_submodules)):
            results.append((target, target, "internal"))
        return results

    matched_base = _match_internal_module(base_mod, internal_modules)
    if matched_base is not None:
        return [(matched_base, matched_base, "internal")]

    return [(f"external:{base_mod}", base_mod, "external")]


def build_dependency_graph(
    repository_id: str,
    discovered_files: list[DiscoveredPythonFile],
    parsed_results: list[ParsedFileResult],
) -> DependencyGraphResponse:
    """Build a NetworkX DiGraph of module imports and annotate internal cycles."""
    file_by_id = {f.file_id: f for f in discovered_files}
    parsed_by_module = {r.file.module_name: r for r in parsed_results}
    internal_modules = set(parsed_by_module.keys())

    graph = nx.DiGraph()

    for mod_name, parsed in sorted(parsed_by_module.items()):
        graph.add_node(
            mod_name,
            label=mod_name,
            kind="internal",
            file_id=parsed.file.file_id,
            file_path=parsed.file.relative_path,
            line_count=parsed.file.line_count,
            function_count=len(parsed.functions),
            class_count=len(parsed.classes),
        )

    edge_statements: dict[tuple[str, str], dict[str, object]] = defaultdict(
        lambda: {"kind": "external", "imports": [], "lines": []}
    )

    for parsed in parsed_results:
        source_mod = parsed.file.module_name
        source_file = file_by_id[parsed.file.file_id]

        for imp in parsed.imports:
            resolved_targets = _classify_import(imp, source_file, internal_modules)
            resolved_mod_names: list[str] = []
            kinds: set[GraphNodeKind] = set()

            for target_id, target_label, kind in resolved_targets:
                kinds.add(kind)
                if kind == "internal":
                    resolved_mod_names.append(target_id)
                else:
                    resolved_mod_names.append(target_label)

                if target_id not in graph:
                    graph.add_node(
                        target_id,
                        label=target_label,
                        kind=kind,
                        file_id=None,
                        file_path=None,
                        line_count=0,
                        function_count=0,
                        class_count=0,
                    )

                if target_id == source_mod:
                    continue

                agg = edge_statements[(source_mod, target_id)]
                agg["kind"] = kind
                imports_list = agg["imports"]
                lines_list = agg["lines"]
                assert isinstance(imports_list, list) and isinstance(lines_list, list)
                if imp.statement not in imports_list:
                    imports_list.append(imp.statement)
                if imp.line not in lines_list:
                    lines_list.append(imp.line)

            imp.resolved_modules = sorted(set(resolved_mod_names))
            if "internal" in kinds:
                imp.is_internal = True
                imp.resolution_status = "internal"
            elif "unresolved" in kinds:
                imp.is_internal = False
                imp.resolution_status = "unresolved"
            else:
                imp.is_internal = False
                imp.resolution_status = "external"

    for (src, dst), meta in sorted(edge_statements.items()):
        graph.add_edge(
            src,
            dst,
            kind=meta["kind"],
            imports=meta["imports"],
            line_numbers=sorted(meta["lines"]),  # type: ignore[arg-type]
        )

    # Detect circular dependencies strictly across internal module nodes
    internal_subgraph = graph.subgraph(internal_modules)
    cycles: list[list[str]] = []
    nodes_in_cycles: set[str] = set()
    edges_in_cycles: set[tuple[str, str]] = set()

    for idx, cycle in enumerate(nx.simple_cycles(internal_subgraph)):
        if idx >= _MAX_CYCLES_TO_REPORT:
            break
        cycles.append(cycle)
        nodes_in_cycles.update(cycle)
        for i, node in enumerate(cycle):
            next_node = cycle[(i + 1) % len(cycle)]
            edges_in_cycles.add((node, next_node))

    nodes: list[GraphNode] = []
    for node_id, attrs in sorted(graph.nodes(data=True), key=lambda item: item[0]):
        nodes.append(
            GraphNode(
                id=node_id,
                label=str(attrs["label"]),
                kind=attrs["kind"],
                file_id=attrs.get("file_id"),
                file_path=attrs.get("file_path"),
                line_count=int(attrs.get("line_count", 0)),
                function_count=int(attrs.get("function_count", 0)),
                class_count=int(attrs.get("class_count", 0)),
                in_cycle=node_id in nodes_in_cycles,
            )
        )

    edges: list[GraphEdge] = []
    for src, dst, attrs in sorted(graph.edges(data=True), key=lambda item: (item[0], item[1])):
        edges.append(
            GraphEdge(
                id=f"{src}->{dst}",
                source=src,
                target=dst,
                kind=attrs["kind"],
                imports=list(attrs.get("imports", [])),
                line_numbers=list(attrs.get("line_numbers", [])),
                in_cycle=(src, dst) in edges_in_cycles,
            )
        )

    external_count = sum(1 for n in nodes if n.kind == "external")
    unresolved_count = sum(1 for n in nodes if n.kind == "unresolved")

    return DependencyGraphResponse(
        repository_id=repository_id,
        nodes=nodes,
        edges=edges,
        internal_module_count=len(internal_modules),
        external_dependency_count=external_count,
        unresolved_dependency_count=unresolved_count,
        circular_dependencies=[CircularDependency(cycle=c) for c in cycles],
    )
