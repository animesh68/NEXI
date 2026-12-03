"""Deterministic recursive Python file discovery inside extracted repositories."""

from dataclasses import dataclass
import hashlib
import os
from pathlib import Path, PurePosixPath

IGNORED_DIRECTORIES: frozenset[str] = frozenset(
    {
        ".git",
        "__pycache__",
        ".venv",
        "venv",
        "node_modules",
        "dist",
        "build",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
    }
)


@dataclass(frozen=True)
class DiscoveredPythonFile:
    """Internal representation of a discovered Python source file."""

    file_id: str
    relative_path: str
    module_name: str
    is_package_init: bool
    size_bytes: int
    disk_path: Path


@dataclass(frozen=True)
class DiscoveryResult:
    """Summary of file discovery across an extracted repository."""

    total_files_discovered: int
    python_files: list[DiscoveredPythonFile]
    import_root_prefix: PurePosixPath | None


def compute_file_id(relative_path: str) -> str:
    """Return a deterministic, path-safe 16-char hex identifier for a relative path."""
    return hashlib.sha256(relative_path.encode("utf-8")).hexdigest()[:16]


def _detect_import_root_prefix(python_rel_paths: list[PurePosixPath], source_root: Path) -> PurePosixPath | None:
    """
    Detect a single non-package wrapper folder (e.g. 'sample-project/' or 'src/')
    for clean module naming while preserving exact repository-relative paths.
    """
    if not python_rel_paths:
        return None

    top_dirs = {p.parts[0] for p in python_rel_paths if len(p.parts) > 1}
    has_root_py_files = any(len(p.parts) == 1 for p in python_rel_paths)

    if not has_root_py_files and len(top_dirs) == 1:
        sole_top = next(iter(top_dirs))
        if not (source_root / sole_top / "__init__.py").exists():
            # Check if there is also a nested 'src' layout inside the wrapper folder
            nested_parts = [PurePosixPath(*p.parts[1:]) for p in python_rel_paths]
            nested_top_dirs = {p.parts[0] for p in nested_parts if len(p.parts) > 1}
            nested_has_root_py = any(len(p.parts) == 1 for p in nested_parts)
            if not nested_has_root_py and nested_top_dirs == {"src"} and not (source_root / sole_top / "src" / "__init__.py").exists():
                return PurePosixPath(sole_top, "src")
            return PurePosixPath(sole_top)

    if not has_root_py_files and top_dirs == {"src"} and not (source_root / "src" / "__init__.py").exists():
        return PurePosixPath("src")

    return None


def _relative_path_to_module(
    rel_path: PurePosixPath,
    import_root_prefix: PurePosixPath | None,
) -> tuple[str, bool]:
    """Convert a repository-relative Python file path into a dotted Python module name."""
    effective_path = rel_path
    if import_root_prefix is not None:
        prefix_parts = import_root_prefix.parts
        if rel_path.parts[: len(prefix_parts)] == prefix_parts:
            effective_path = PurePosixPath(*rel_path.parts[len(prefix_parts) :])

    parts = list(effective_path.parts)
    is_package_init = parts[-1] == "__init__.py"
    if is_package_init:
        module_parts = parts[:-1]
        return (".".join(module_parts) if module_parts else "__init__"), True

    stem = effective_path.stem
    module_parts = [*parts[:-1], stem]
    return ".".join(module_parts), False


def discover_python_files(source_root: Path) -> DiscoveryResult:
    """Recursively discover Python files under source_root, skipping ignored directories."""
    resolved_root = source_root.resolve()
    total_files = 0
    python_rel_paths: list[PurePosixPath] = []
    file_sizes: dict[PurePosixPath, int] = {}

    for current_dir, dir_names, file_names in os.walk(resolved_root, followlinks=False):
        # Prune ignored or symlinked directories in place
        dir_names[:] = sorted(
            d
            for d in dir_names
            if d not in IGNORED_DIRECTORIES and not (Path(current_dir) / d).is_symlink()
        )

        current_path = Path(current_dir)
        for file_name in sorted(file_names):
            candidate = current_path / file_name
            if candidate.is_symlink() or not candidate.is_file():
                continue

            total_files += 1
            if candidate.suffix == ".py":
                rel = PurePosixPath(*candidate.relative_to(resolved_root).parts)
                python_rel_paths.append(rel)
                file_sizes[rel] = candidate.stat().st_size

    import_root_prefix = _detect_import_root_prefix(python_rel_paths, resolved_root)
    discovered: list[DiscoveredPythonFile] = []

    for rel in sorted(python_rel_paths, key=lambda p: p.as_posix()):
        rel_str = rel.as_posix()
        module_name, is_pkg_init = _relative_path_to_module(rel, import_root_prefix)
        discovered.append(
            DiscoveredPythonFile(
                file_id=compute_file_id(rel_str),
                relative_path=rel_str,
                module_name=module_name,
                is_package_init=is_pkg_init,
                size_bytes=file_sizes[rel],
                disk_path=resolved_root / Path(*rel.parts),
            )
        )

    return DiscoveryResult(
        total_files_discovered=total_files,
        python_files=discovered,
        import_root_prefix=import_root_prefix,
    )
