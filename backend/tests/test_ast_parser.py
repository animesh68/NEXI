"""AST parser unit tests covering all Phase 1 Python language constructs and edge cases."""

from pathlib import Path

from app.core.config import Settings
from app.services.file_discovery import DiscoveredPythonFile, compute_file_id
from app.services.python_ast import ParsedFileResult, parse_python_file


def _parse_snippet(tmp_path: Path, rel_path: str, source: str, module_name: str = "sample") -> ParsedFileResult:
    file_path = tmp_path / rel_path
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(source, encoding="utf-8")
    discovered = DiscoveredPythonFile(
        file_id=compute_file_id(rel_path),
        relative_path=rel_path,
        module_name=module_name,
        is_package_init=rel_path.endswith("__init__.py"),
        size_bytes=file_path.stat().st_size,
        disk_path=file_path,
    )
    return parse_python_file(discovered, Settings(workspace_root=tmp_path))


def test_simple_and_multiple_functions(tmp_path: Path) -> None:
    """Cases 1 & 2: Simple Python functions and multiple functions in one file."""
    src = '''
def add(a: int, b: int) -> int:
    return a + b

def greet(name: str, *tags: str, **meta: str) -> str:
    return name
'''
    result = _parse_snippet(tmp_path, "sample.py", src)
    assert result.file.parse_status == "parsed"
    assert [f.name for f in result.functions] == ["add", "greet"]
    assert result.functions[0].arguments == ["a", "b"]
    assert result.functions[1].arguments == ["name", "*tags", "**meta"]
    assert result.functions[0].start_line == 2
    assert result.functions[0].end_line == 3


def test_classes_methods_inheritance_and_decorators(tmp_path: Path) -> None:
    """Cases 3, 4 & 5: Classes, methods, inheritance, and decorators."""
    src = '''
def track(fn):
    return fn

class BaseModel:
    pass

@track
class User(BaseModel):
    @staticmethod
    def validate_email(email: str) -> bool:
        return "@" in email

    def display(self) -> str:
        return self.validate_email("a@b.com")
'''
    result = _parse_snippet(tmp_path, "models.py", src, module_name="models")
    assert len(result.classes) == 2
    user_cls = next(c for c in result.classes if c.name == "User")
    assert user_cls.bases == ["BaseModel"]
    assert user_cls.decorators == ["track"]
    assert [m.name for m in user_cls.methods] == ["validate_email", "display"]
    assert user_cls.methods[0].decorators == ["staticmethod"]
    assert user_cls.methods[0].parent_class == "User"

    display_calls = {c.callee_name: c for c in user_cls.methods[1].calls}
    assert display_calls["self.validate_email"].resolution_status == "resolved"


def test_nested_and_async_functions(tmp_path: Path) -> None:
    """Cases 6 & 7: Nested functions and async functions."""
    src = '''
async def fetch_data(url: str):
    async def inner_parse(raw: str):
        return len(raw)

    return await inner_parse(url)
'''
    result = _parse_snippet(tmp_path, "async_mod.py", src)
    assert len(result.functions) == 2
    outer, inner = result.functions
    assert outer.name == "fetch_data"
    assert outer.is_async is True
    assert outer.parent_function is None
    assert inner.name == "inner_parse"
    assert inner.is_async is True
    assert inner.parent_function == "sample.fetch_data"

    outer_calls = {c.callee_name: c for c in outer.calls}
    assert outer_calls["inner_parse"].resolution_status == "resolved"
    # Nested call 'len' belongs only to inner_parse, not outer
    assert "len" not in outer_calls
    inner_calls = {c.callee_name: c for c in inner.calls}
    assert inner_calls["len"].resolution_status == "resolved"


def test_imports_regular_from_relative_and_aliased(tmp_path: Path) -> None:
    """Cases 8, 9, 10 & 11: Regular, from, relative, and aliased imports."""
    src = '''
import os
import json as json_lib
from pathlib import Path
from . import helpers
from ..models.user import User as UserModel
'''
    result = _parse_snippet(tmp_path, "pkg/svc.py", src, module_name="pkg.svc")
    assert len(result.imports) == 5

    imp_os, imp_json, imp_path, imp_rel, imp_rel_alias = result.imports
    assert imp_os.kind == "import"
    assert imp_os.names[0].name == "os"
    assert imp_json.names[0].alias == "json_lib"
    assert imp_path.kind == "from"
    assert imp_path.module == "pathlib"
    assert imp_rel.level == 1
    assert imp_rel.module is None
    assert imp_rel_alias.level == 2
    assert imp_rel_alias.module == "models.user"
    assert imp_rel_alias.names[0].name == "User"
    assert imp_rel_alias.names[0].alias == "UserModel"


def test_function_calls_resolved_unresolved_and_ambiguous(tmp_path: Path) -> None:
    """Cases 12 & 13: Resolved calls, unresolved calls, dynamic calls, and wildcard ambiguity."""
    src = '''
import json as js
from utils import format_name

def helper():
    return "ok"

def run(obj, items):
    a = helper()
    b = format_name("x")
    c = js.dumps({"a": 1})
    d = obj.save()
    e = missing_fn()
    f = items[0]()
    return a, b, c, d, e, f
'''
    result = _parse_snippet(tmp_path, "calls.py", src, module_name="calls")
    run_fn = next(f for f in result.functions if f.name == "run")
    calls = {c.callee_name: c for c in run_fn.calls}

    assert calls["helper"].resolution_status == "resolved"
    assert calls["format_name"].resolution_status == "resolved"
    assert calls["js.dumps"].resolution_status == "resolved"
    assert calls["obj.save"].resolution_status == "unresolved"
    assert calls["missing_fn"].resolution_status == "unresolved"
    assert calls["items[0]"].call_type == "dynamic"
    assert calls["items[0]"].resolution_status == "unresolved"


def test_wildcard_import_marks_unknown_call_ambiguous(tmp_path: Path) -> None:
    """Calls that could originate from a wildcard import are marked ambiguous."""
    src = '''
from shared_utils import *

def run():
    return custom_transform(42)
'''
    result = _parse_snippet(tmp_path, "ambig.py", src, module_name="ambig")
    run_fn = result.functions[0]
    assert run_fn.calls[0].callee_name == "custom_transform"
    assert run_fn.calls[0].resolution_status == "ambiguous"


def test_syntax_error_and_empty_python_file(tmp_path: Path) -> None:
    """Cases 14 & 15: Syntax error recording and empty Python file handling."""
    bad_src = "def broken(:\n    pass\n"
    bad_result = _parse_snippet(tmp_path, "broken.py", bad_src, module_name="broken")
    assert bad_result.file.parse_status == "syntax_error"
    assert bad_result.parse_error is not None
    assert bad_result.parse_error.error.line == 1

    empty_result = _parse_snippet(tmp_path, "empty.py", "", module_name="empty")
    assert empty_result.file.parse_status == "parsed"
    assert empty_result.file.line_count == 0
    assert empty_result.functions == []
    assert empty_result.classes == []
    assert empty_result.imports == []
