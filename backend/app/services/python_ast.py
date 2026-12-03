"""Static Python AST parser extracting functions, classes, imports, and call expressions."""

import ast
import builtins
from dataclasses import dataclass, field
from pathlib import Path

from app.core.config import Settings
from app.schemas.repository import (
    ClassInfo,
    DiscoveredFile,
    FileParseErrorRecord,
    FunctionCallInfo,
    FunctionInfo,
    ImportInfo,
    ImportNameInfo,
    ParseErrorInfo,
)
from app.services.file_discovery import DiscoveredPythonFile

_PYTHON_BUILTINS: frozenset[str] = frozenset(dir(builtins))


@dataclass
class ParsedFileResult:
    """Intermediate AST extraction result for a single Python file."""

    file: DiscoveredFile
    functions: list[FunctionInfo] = field(default_factory=list)
    classes: list[ClassInfo] = field(default_factory=list)
    imports: list[ImportInfo] = field(default_factory=list)
    parse_error: FileParseErrorRecord | None = None
    imported_module_aliases: dict[str, str] = field(default_factory=dict)
    imported_symbol_targets: dict[str, tuple[str, str]] = field(default_factory=dict)
    has_star_import: bool = False


def _format_arguments(args: ast.arguments) -> list[str]:
    """Extract readable parameter signatures from an AST arguments node."""
    formatted: list[str] = []
    for arg in getattr(args, "posonlyargs", []):
        formatted.append(arg.arg)
    for arg in args.args:
        formatted.append(arg.arg)
    if args.vararg is not None:
        formatted.append(f"*{args.vararg.arg}")
    for arg in args.kwonlyargs:
        formatted.append(arg.arg)
    if args.kwarg is not None:
        formatted.append(f"**{args.kwarg.arg}")
    return formatted


def _safe_unparse(node: ast.AST) -> str:
    """Unparse an AST expression safely, returning a placeholder on unexpected nodes."""
    try:
        return ast.unparse(node)
    except Exception:
        return "<expression>"


def _format_import_statement(node: ast.Import | ast.ImportFrom, source_text: str) -> str:
    """Extract or reconstruct the original import statement text."""
    segment = ast.get_source_segment(source_text, node)
    if segment:
        return " ".join(segment.strip().splitlines())
    return _safe_unparse(node)


def _collect_direct_calls(body: list[ast.stmt]) -> list[ast.Call]:
    """Collect Call nodes inside statements without descending into nested defs/classes."""
    calls: list[ast.Call] = []

    def visit(node: ast.AST) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            return
        if isinstance(node, ast.Call):
            calls.append(node)
        for child in ast.iter_child_nodes(node):
            visit(child)

    for stmt in body:
        visit(stmt)
    return calls


class _ModuleASTVisitor(ast.NodeVisitor):
    """Collects top-level/nested imports, classes, functions, and calls deterministically."""

    def __init__(self, file_info: DiscoveredPythonFile, source_text: str) -> None:
        self.file_info = file_info
        self.source_text = source_text
        self.imports: list[ImportInfo] = []
        self.functions: list[FunctionInfo] = []
        self.classes: list[ClassInfo] = []
        self.imported_module_aliases: dict[str, str] = {}
        self.imported_symbol_targets: dict[str, tuple[str, str]] = {}
        self.has_star_import = False

        self._class_stack: list[tuple[str, str, set[str]]] = []
        self._func_stack: list[str] = []
        self._module_defined_symbols: set[str] = set()

    def pre_collect_module_symbols(self, tree: ast.Module) -> None:
        """Record top-level functions and classes for same-module call resolution."""
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                self._module_defined_symbols.add(node.name)

    def visit_Import(self, node: ast.Import) -> None:
        names: list[ImportNameInfo] = []
        for alias in node.names:
            names.append(ImportNameInfo(name=alias.name, alias=alias.asname))
            bound_name = alias.asname or alias.name.split(".", 1)[0]
            target_module = alias.name if alias.asname else alias.name.split(".", 1)[0]
            self.imported_module_aliases[bound_name] = target_module

        self.imports.append(
            ImportInfo(
                file_id=self.file_info.file_id,
                file_path=self.file_info.relative_path,
                line=node.lineno,
                end_line=getattr(node, "end_lineno", node.lineno) or node.lineno,
                statement=_format_import_statement(node, self.source_text),
                kind="import",
                module=None,
                level=0,
                names=names,
            )
        )

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        names: list[ImportNameInfo] = []
        raw_module = node.module or ""
        module_display = ("." * node.level) + raw_module

        for alias in node.names:
            names.append(ImportNameInfo(name=alias.name, alias=alias.asname))
            if alias.name == "*":
                self.has_star_import = True
            else:
                bound_name = alias.asname or alias.name
                self.imported_symbol_targets[bound_name] = (
                    module_display or ".",
                    alias.name,
                )

        self.imports.append(
            ImportInfo(
                file_id=self.file_info.file_id,
                file_path=self.file_info.relative_path,
                line=node.lineno,
                end_line=getattr(node, "end_lineno", node.lineno) or node.lineno,
                statement=_format_import_statement(node, self.source_text),
                kind="from",
                module=node.module,
                level=node.level,
                names=names,
            )
        )

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        parent_qual = self._class_stack[-1][1] if self._class_stack else self.file_info.module_name
        qualified_name = f"{parent_qual}.{node.name}"
        method_names = {
            stmt.name
            for stmt in node.body
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        bases = [_safe_unparse(base) for base in node.bases]
        decorators = [_safe_unparse(dec) for dec in node.decorator_list]

        class_info = ClassInfo(
            name=node.name,
            qualified_name=qualified_name,
            file_id=self.file_info.file_id,
            file_path=self.file_info.relative_path,
            start_line=node.lineno,
            end_line=getattr(node, "end_lineno", node.lineno) or node.lineno,
            bases=bases,
            decorators=decorators,
            methods=[],
        )
        self.classes.append(class_info)

        self._class_stack.append((node.name, qualified_name, method_names))
        for stmt in node.body:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                method_info = self._record_function(stmt, class_info=class_info)
                class_info.methods.append(method_info)
            else:
                self.visit(stmt)
        self._class_stack.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._record_function(node, class_info=None)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._record_function(node, class_info=None)

    def _record_function(
        self,
        node: ast.FunctionDef | ast.AsyncFunctionDef,
        class_info: ClassInfo | None,
    ) -> FunctionInfo:
        parent_class = self._class_stack[-1][0] if self._class_stack else None
        parent_function = self._func_stack[-1] if self._func_stack else None

        if self._func_stack:
            base_qual = self._func_stack[-1]
        elif self._class_stack:
            base_qual = self._class_stack[-1][1]
        else:
            base_qual = self.file_info.module_name

        qualified_name = f"{base_qual}.{node.name}"

        # Collect nested defs inside this function body for local call resolution
        local_nested_defs = {
            stmt.name
            for stmt in node.body
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        }
        calls = [
            self._resolve_call(call_node, local_nested_defs)
            for call_node in _collect_direct_calls(node.body)
        ]

        func_info = FunctionInfo(
            name=node.name,
            qualified_name=qualified_name,
            file_id=self.file_info.file_id,
            file_path=self.file_info.relative_path,
            start_line=node.lineno,
            end_line=getattr(node, "end_lineno", node.lineno) or node.lineno,
            arguments=_format_arguments(node.args),
            decorators=[_safe_unparse(dec) for dec in node.decorator_list],
            is_async=isinstance(node, ast.AsyncFunctionDef),
            parent_class=parent_class,
            parent_function=parent_function,
            calls=calls,
        )
        self.functions.append(func_info)

        # Recurse into the function body to capture nested functions, classes, and local imports
        self._func_stack.append(qualified_name)
        for stmt in node.body:
            self.visit(stmt)
        self._func_stack.pop()

        return func_info

    def _resolve_call(
        self,
        node: ast.Call,
        local_nested_defs: set[str],
    ) -> FunctionCallInfo:
        line = node.lineno
        end_line = getattr(node, "end_lineno", node.lineno) or node.lineno
        func_expr = node.func

        if isinstance(func_expr, ast.Name):
            callee = func_expr.id
            if callee in local_nested_defs:
                return FunctionCallInfo(
                    callee_name=callee,
                    call_type="direct",
                    line=line,
                    end_line=end_line,
                    resolution_status="resolved",
                    resolved_target=f"{self._func_stack[-1] if self._func_stack else self.file_info.module_name}.{callee}",
                    evidence="Defined as nested symbol in enclosing function.",
                )
            if callee in self._module_defined_symbols:
                return FunctionCallInfo(
                    callee_name=callee,
                    call_type="direct",
                    line=line,
                    end_line=end_line,
                    resolution_status="resolved",
                    resolved_target=f"{self.file_info.module_name}.{callee}",
                    evidence=f"Defined in module '{self.file_info.module_name}'.",
                )
            if callee in self.imported_symbol_targets:
                mod_name, orig_sym = self.imported_symbol_targets[callee]
                return FunctionCallInfo(
                    callee_name=callee,
                    call_type="direct",
                    line=line,
                    end_line=end_line,
                    resolution_status="resolved",
                    resolved_target=f"{mod_name}.{orig_sym}",
                    evidence=f"Imported statically from '{mod_name}' as '{orig_sym}'.",
                )
            if callee in _PYTHON_BUILTINS:
                return FunctionCallInfo(
                    callee_name=callee,
                    call_type="direct",
                    line=line,
                    end_line=end_line,
                    resolution_status="resolved",
                    resolved_target=f"builtins.{callee}",
                    evidence="Python built-in symbol.",
                )
            if self.has_star_import:
                return FunctionCallInfo(
                    callee_name=callee,
                    call_type="direct",
                    line=line,
                    end_line=end_line,
                    resolution_status="ambiguous",
                    resolved_target=None,
                    evidence="Module contains wildcard ('*') import; target cannot be determined unambiguously.",
                )
            return FunctionCallInfo(
                callee_name=callee,
                call_type="direct",
                line=line,
                end_line=end_line,
                resolution_status="unresolved",
                resolved_target=None,
                evidence="No matching local definition or static import found in module.",
            )

        if isinstance(func_expr, ast.Attribute):
            callee = _safe_unparse(func_expr)
            receiver = func_expr.value
            if isinstance(receiver, ast.Name):
                receiver_name = receiver.id
                if receiver_name == "self" and self._class_stack:
                    cls_name, cls_qual, method_names = self._class_stack[-1]
                    if func_expr.attr in method_names:
                        return FunctionCallInfo(
                            callee_name=callee,
                            call_type="attribute",
                            line=line,
                            end_line=end_line,
                            resolution_status="resolved",
                            resolved_target=f"{cls_qual}.{func_expr.attr}",
                            evidence=f"Method '{func_expr.attr}' defined on class '{cls_name}'.",
                        )
                if receiver_name in self.imported_module_aliases:
                    target_mod = self.imported_module_aliases[receiver_name]
                    return FunctionCallInfo(
                        callee_name=callee,
                        call_type="attribute",
                        line=line,
                        end_line=end_line,
                        resolution_status="resolved",
                        resolved_target=f"{target_mod}.{func_expr.attr}",
                        evidence=f"Attribute call on imported module alias '{receiver_name}' ({target_mod}).",
                    )

            return FunctionCallInfo(
                callee_name=callee,
                call_type="attribute",
                line=line,
                end_line=end_line,
                resolution_status="unresolved",
                resolved_target=None,
                evidence="Attribute receiver type cannot be resolved reliably without runtime or full type inference.",
            )

        return FunctionCallInfo(
            callee_name=_safe_unparse(func_expr),
            call_type="dynamic",
            line=line,
            end_line=end_line,
            resolution_status="unresolved",
            resolved_target=None,
            evidence="Dynamic call expression cannot be resolved statically.",
        )


def parse_python_file(
    discovered_file: DiscoveredPythonFile,
    settings: Settings,
) -> ParsedFileResult:
    """Statically parse a discovered Python file using ast.parse without executing code."""
    if discovered_file.size_bytes > settings.max_source_file_bytes:
        error_info = ParseErrorInfo(
            message=(
                f"File size ({discovered_file.size_bytes} bytes) exceeds per-file parsing limit "
                f"({settings.max_source_file_bytes} bytes)."
            )
        )
        file_meta = DiscoveredFile(
            file_id=discovered_file.file_id,
            relative_path=discovered_file.relative_path,
            module_name=discovered_file.module_name,
            size_bytes=discovered_file.size_bytes,
            line_count=0,
            parse_status="skipped",
            parse_error=error_info,
        )
        return ParsedFileResult(
            file=file_meta,
            parse_error=FileParseErrorRecord(
                file_id=discovered_file.file_id,
                file_path=discovered_file.relative_path,
                error=error_info,
            ),
        )

    try:
        source_text = discovered_file.disk_path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        error_info = ParseErrorInfo(message=f"File is not valid UTF-8 text: {exc}")
        file_meta = DiscoveredFile(
            file_id=discovered_file.file_id,
            relative_path=discovered_file.relative_path,
            module_name=discovered_file.module_name,
            size_bytes=discovered_file.size_bytes,
            line_count=0,
            parse_status="syntax_error",
            parse_error=error_info,
        )
        return ParsedFileResult(
            file=file_meta,
            parse_error=FileParseErrorRecord(
                file_id=discovered_file.file_id,
                file_path=discovered_file.relative_path,
                error=error_info,
            ),
        )

    line_count = len(source_text.splitlines())

    try:
        tree = ast.parse(source_text, filename=discovered_file.relative_path)
    except SyntaxError as exc:
        error_info = ParseErrorInfo(
            message=exc.msg or "Syntax error",
            line=exc.lineno,
            offset=exc.offset,
            text=exc.text.rstrip("\r\n") if exc.text else None,
        )
        file_meta = DiscoveredFile(
            file_id=discovered_file.file_id,
            relative_path=discovered_file.relative_path,
            module_name=discovered_file.module_name,
            size_bytes=discovered_file.size_bytes,
            line_count=line_count,
            parse_status="syntax_error",
            parse_error=error_info,
        )
        return ParsedFileResult(
            file=file_meta,
            parse_error=FileParseErrorRecord(
                file_id=discovered_file.file_id,
                file_path=discovered_file.relative_path,
                error=error_info,
            ),
        )

    visitor = _ModuleASTVisitor(discovered_file, source_text)
    visitor.pre_collect_module_symbols(tree)
    visitor.visit(tree)

    file_meta = DiscoveredFile(
        file_id=discovered_file.file_id,
        relative_path=discovered_file.relative_path,
        module_name=discovered_file.module_name,
        size_bytes=discovered_file.size_bytes,
        line_count=line_count,
        parse_status="parsed",
        parse_error=None,
    )

    return ParsedFileResult(
        file=file_meta,
        functions=visitor.functions,
        classes=visitor.classes,
        imports=visitor.imports,
        parse_error=None,
        imported_module_aliases=visitor.imported_module_aliases,
        imported_symbol_targets=visitor.imported_symbol_targets,
        has_star_import=visitor.has_star_import,
    )
