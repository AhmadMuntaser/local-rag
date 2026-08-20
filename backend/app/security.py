"""Security primitives shared by ingestion, editing, and download.

Pure, unit-testable helpers: magic-byte MIME detection (never trust the file
extension), filename sanitization, path-traversal-safe joins, opaque id
generation, and size enforcement. The only I/O performed here is ``os.path``
resolution inside :func:`safe_join`.
"""

from __future__ import annotations

import os
import re
import uuid
import zipfile
from io import BytesIO

# --------------------------------------------------------------------------- #
# Exceptions
# --------------------------------------------------------------------------- #


class SecurityError(Exception):
    """Base class for security-related failures."""


class UnsupportedFileType(SecurityError):
    """Raised when a file's detected type is not allowed."""


class FileTooLarge(SecurityError):
    """Raised when an upload exceeds the configured size cap."""


class PathTraversal(SecurityError):
    """Raised when a resolved path escapes its base directory."""


# --------------------------------------------------------------------------- #
# Allowed types
# --------------------------------------------------------------------------- #

#: Canonical detected type -> human label.
ALLOWED_TYPES: dict[str, str] = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "txt": "text/plain",
    "md": "text/markdown",
}


def is_allowed(mime: str | None) -> bool:
    """Return True if ``mime`` is one of the canonical allowed types."""
    return mime in ALLOWED_TYPES


# --------------------------------------------------------------------------- #
# Magic-byte detection
# --------------------------------------------------------------------------- #

_PDF_MAGIC = b"%PDF"
_ZIP_MAGIC = b"PK\x03\x04"


def _looks_like_docx(head_bytes: bytes) -> bool:
    """Verify a ZIP container is actually a DOCX (OOXML word document)."""
    try:
        with zipfile.ZipFile(BytesIO(head_bytes)) as zf:
            names = zf.namelist()
    except zipfile.BadZipFile:
        # We may only have a partial header; treat as not-a-valid-docx here.
        return False
    if "[Content_Types].xml" not in names:
        return False
    return any(n.startswith("word/") for n in names)


def detect_mime(head_bytes: bytes) -> str | None:
    """Detect a canonical file type from leading bytes.

    Returns one of ``"pdf"``, ``"docx"``, ``"txt"``, ``"md"`` or ``None``.
    The file extension is intentionally ignored; only content is trusted.

    For reliable DOCX detection the full file bytes should be passed (a ZIP
    central directory is at the end of the file). TXT/MD are detected as the
    fallback when the bytes decode cleanly as UTF-8 text.
    """
    if not head_bytes:
        return None

    if head_bytes[:4] == _PDF_MAGIC:
        return "pdf"

    if head_bytes[:4] == _ZIP_MAGIC:
        # Could be DOCX (OOXML) or another ZIP-based format.
        if _looks_like_docx(head_bytes):
            return "docx"
        return None

    # Plain text / markdown: must decode as UTF-8 without NUL bytes.
    if b"\x00" in head_bytes[:1024]:
        return None
    try:
        head_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return None
    # We cannot reliably distinguish md from txt by content; caller may refine
    # by extension for labelling, but both are treated as text. Default to txt.
    return "txt"


# --------------------------------------------------------------------------- #
# Filename sanitization
# --------------------------------------------------------------------------- #

_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")
_UNSAFE = re.compile(r'[<>:"/\\|?*]')
_MULTISPACE = re.compile(r"\s+")

_MAX_NAME_LEN = 180


def sanitize_filename(name: str) -> str:
    """Reduce an arbitrary (possibly hostile) name to a safe basename.

    Strips directory components and control chars, replaces unsafe characters,
    collapses whitespace, and caps the length. Never returns an empty string.
    """
    if not name:
        return "file"
    # Strip any path components (both separators).
    base = os.path.basename(name.replace("\\", "/"))
    base = _CONTROL_CHARS.sub("", base)
    base = _UNSAFE.sub("_", base)
    base = _MULTISPACE.sub(" ", base).strip().strip(".")
    if not base:
        base = "file"
    if len(base) > _MAX_NAME_LEN:
        root, ext = os.path.splitext(base)
        keep = _MAX_NAME_LEN - len(ext)
        base = root[: max(1, keep)] + ext
    return base


# --------------------------------------------------------------------------- #
# Path-traversal-safe join
# --------------------------------------------------------------------------- #


def safe_join(base_dir: str, *parts: str) -> str:
    """Join ``parts`` onto ``base_dir`` and assert the result stays inside it.

    Raises :class:`PathTraversal` if the resolved path escapes ``base_dir``
    (via ``..``, absolute components, or symlink escapes). Used on EVERY
    filesystem operation.
    """
    base_real = os.path.realpath(base_dir)
    candidate = os.path.realpath(os.path.join(base_real, *parts))
    # Ensure candidate == base_real or is a descendant of it.
    if candidate != base_real and not candidate.startswith(base_real + os.sep):
        raise PathTraversal(f"path escapes base directory: {candidate!r} !< {base_real!r}")
    return candidate


# --------------------------------------------------------------------------- #
# Ids and size enforcement
# --------------------------------------------------------------------------- #


def new_id() -> str:
    """Return an opaque, collision-resistant id (uuid4 hex)."""
    return uuid.uuid4().hex


def enforce_size(nbytes: int, max_mb: int) -> None:
    """Raise :class:`FileTooLarge` when ``nbytes`` exceeds ``max_mb`` megabytes."""
    if nbytes > max_mb * 1024 * 1024:
        raise FileTooLarge(f"file is {nbytes} bytes; limit is {max_mb} MB")
