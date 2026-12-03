"""Security-hardened ZIP validation and extraction for untrusted repositories."""

from dataclasses import dataclass
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
from typing import BinaryIO
import zipfile
import zlib

from app.core.config import Settings

_DRIVE_PREFIX_RE = re.compile(r"^[A-Za-z]:")
_STREAM_CHUNK_SIZE = 64 * 1024  # 64 KB


class ArchiveSecurityError(Exception):
    """Raised when an uploaded archive violates validation or security limits."""

    def __init__(self, detail: str, status_code: int = 400) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


@dataclass(frozen=True)
class ExtractedArchiveResult:
    """Metadata produced after validating and safely extracting a ZIP archive."""

    compressed_size_bytes: int
    extracted_size_bytes: int
    entry_count: int


def _validate_archive_entry_path(raw_name: str, is_dir: bool) -> PurePosixPath | None:
    """Validate and normalize a ZIP entry path, rejecting traversal and unsafe paths."""
    if "\x00" in raw_name:
        raise ArchiveSecurityError("Archive entry contains null bytes.")

    normalized = raw_name.replace("\\", "/")
    if normalized.startswith("/") or _DRIVE_PREFIX_RE.match(normalized):
        raise ArchiveSecurityError(
            f"Archive contains an unsafe absolute path: '{raw_name}'."
        )

    stripped = normalized.rstrip("/")
    if not stripped:
        if is_dir:
            return None
        raise ArchiveSecurityError("Archive contains an entry with an empty filename.")

    parts = stripped.split("/")
    for part in parts:
        if part in ("", ".", ".."):
            raise ArchiveSecurityError(
                f"Archive contains a path traversal or invalid segment: '{raw_name}'."
            )

    return PurePosixPath(*parts)


def _ensure_safe_zip_entry_mode(info: zipfile.ZipInfo) -> None:
    """Reject symbolic links and non-regular archive entries."""
    unix_mode = (info.external_attr >> 16) & 0xFFFF
    file_type = stat.S_IFMT(unix_mode)
    if file_type != 0:
        if stat.S_ISLNK(unix_mode):
            raise ArchiveSecurityError(
                f"Archive contains a symbolic link, which is not permitted: '{info.filename}'."
            )
        if not (stat.S_ISREG(unix_mode) or stat.S_ISDIR(unix_mode)):
            raise ArchiveSecurityError(
                f"Archive contains an unsupported special file type: '{info.filename}'."
            )


def stream_upload_to_tempfile(
    upload_stream: BinaryIO,
    temp_zip_path: Path,
    max_upload_bytes: int,
) -> int:
    """Write uploaded bytes to disk while enforcing the compressed size limit."""
    total_written = 0
    temp_zip_path.parent.mkdir(parents=True, exist_ok=True)
    with temp_zip_path.open("wb") as out_file:
        while True:
            chunk = upload_stream.read(_STREAM_CHUNK_SIZE)
            if not chunk:
                break
            total_written += len(chunk)
            if total_written > max_upload_bytes:
                raise ArchiveSecurityError(
                    f"Compressed upload exceeds maximum allowed size of {max_upload_bytes} bytes.",
                    status_code=413,
                )
            out_file.write(chunk)

    if total_written == 0:
        raise ArchiveSecurityError("Uploaded ZIP file is empty.")

    return total_written


def extract_zip_safely(
    zip_path: Path,
    destination_dir: Path,
    settings: Settings,
    compressed_size_bytes: int,
) -> ExtractedArchiveResult:
    """Validate and extract a ZIP archive into destination_dir with strict security guards."""
    dest_root = destination_dir.resolve()
    dest_root.mkdir(parents=True, exist_ok=True)

    try:
        with zipfile.ZipFile(zip_path, mode="r") as archive:
            infos = archive.infolist()
            if not infos:
                raise ArchiveSecurityError("Uploaded ZIP archive contains no entries.")

            if len(infos) > settings.max_file_count:
                raise ArchiveSecurityError(
                    f"Archive entry count ({len(infos)}) exceeds maximum allowed limit ({settings.max_file_count}).",
                    status_code=413,
                )

            seen_paths: set[str] = set()
            declared_total_bytes = 0
            validated_entries: list[tuple[zipfile.ZipInfo, PurePosixPath | None]] = []

            for info in infos:
                _ensure_safe_zip_entry_mode(info)
                rel_path = _validate_archive_entry_path(info.filename, info.is_dir())
                if rel_path is None:
                    continue

                rel_key = rel_path.as_posix()
                if rel_key in seen_paths:
                    raise ArchiveSecurityError(
                        f"Archive contains duplicate path entry: '{rel_key}'."
                    )
                seen_paths.add(rel_key)

                if not info.is_dir():
                    declared_total_bytes += info.file_size
                    if declared_total_bytes > settings.max_extracted_bytes:
                        raise ArchiveSecurityError(
                            f"Archive extracted size exceeds maximum allowed limit of {settings.max_extracted_bytes} bytes.",
                            status_code=413,
                        )

                    if info.file_size > settings.compression_ratio_min_bytes:
                        if info.compress_size <= 0:
                            raise ArchiveSecurityError(
                                f"Archive entry '{rel_key}' has invalid compressed size metadata."
                            )
                        ratio = info.file_size / info.compress_size
                        if ratio > settings.max_compression_ratio:
                            raise ArchiveSecurityError(
                                f"Archive entry '{rel_key}' exceeds maximum compression ratio ({ratio:.1f}x > {settings.max_compression_ratio:.1f}x).",
                                status_code=413,
                            )

                validated_entries.append((info, rel_path))

            actual_total_extracted = 0
            extracted_entries = 0

            for info, rel_path in validated_entries:
                if rel_path is None:
                    continue
                target_path = (dest_root / Path(*rel_path.parts)).resolve()
                if not target_path.is_relative_to(dest_root):
                    raise ArchiveSecurityError(
                        f"Archive entry escapes repository workspace: '{info.filename}'."
                    )

                if info.is_dir():
                    target_path.mkdir(parents=True, exist_ok=True, mode=0o755)
                    continue

                target_path.parent.mkdir(parents=True, exist_ok=True, mode=0o755)
                if target_path.exists():
                    raise ArchiveSecurityError(
                        f"Archive entry collides with an existing path: '{rel_path.as_posix()}'."
                    )

                with archive.open(info, mode="r") as src_member, target_path.open("wb") as dst_file:
                    while True:
                        chunk = src_member.read(_STREAM_CHUNK_SIZE)
                        if not chunk:
                            break
                        actual_total_extracted += len(chunk)
                        if actual_total_extracted > settings.max_extracted_bytes:
                            raise ArchiveSecurityError(
                                f"Decompressed archive stream exceeds maximum allowed size of {settings.max_extracted_bytes} bytes.",
                                status_code=413,
                            )
                        dst_file.write(chunk)

                target_path.chmod(0o644)
                extracted_entries += 1

            return ExtractedArchiveResult(
                compressed_size_bytes=compressed_size_bytes,
                extracted_size_bytes=actual_total_extracted,
                entry_count=extracted_entries,
            )

    except ArchiveSecurityError:
        shutil.rmtree(dest_root, ignore_errors=True)
        raise
    except (zipfile.BadZipFile, zipfile.LargeZipFile, zlib.error, EOFError) as exc:
        shutil.rmtree(dest_root, ignore_errors=True)
        raise ArchiveSecurityError(f"Invalid or corrupted ZIP archive: {exc}") from exc
    except OSError as exc:
        shutil.rmtree(dest_root, ignore_errors=True)
        raise ArchiveSecurityError(f"Failed to extract ZIP archive safely: {exc}") from exc
