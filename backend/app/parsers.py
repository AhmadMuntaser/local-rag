"""Safe document parsers for PDF / DOCX / TXT / MD.

Extract text and structural units (page / section) from untrusted files. All
file access uses validated absolute paths; no network access and no resolution
of external references. Malformed files raise :class:`ParseError`.
"""

from __future__ import annotations

from dataclasses import dataclass


class ParseError(Exception):
    """Raised when a document cannot be parsed."""


@dataclass
class Segment:
    """A logical unit of a document (a page or a section/paragraph group)."""

    text: str
    page_or_section: str


def parse(stored_path: str, doc_type: str) -> list[Segment]:
    """Return ordered segments for a stored document.

    ``stored_path`` must already be a validated absolute path (see
    :func:`app.security.safe_join`).
    """
    if doc_type == "pdf":
        return _parse_pdf(stored_path)
    if doc_type == "docx":
        return _parse_docx(stored_path)
    if doc_type in ("txt", "md"):
        return _parse_text(stored_path, doc_type)
    raise ParseError(f"unsupported doc_type: {doc_type!r}")


def extract_full_text(stored_path: str, doc_type: str) -> str:
    """Concatenate all segment text (used for preview)."""
    segments = parse(stored_path, doc_type)
    return "\n\n".join(s.text for s in segments)


# --------------------------------------------------------------------------- #
# PDF (PyMuPDF / fitz)
# --------------------------------------------------------------------------- #


def _parse_pdf(path: str) -> list[Segment]:
    try:
        import fitz  # PyMuPDF
    except ImportError as exc:  # pragma: no cover - dependency guard
        raise ParseError("PyMuPDF (fitz) is not installed") from exc

    segments: list[Segment] = []
    try:
        # Open read-only; PyMuPDF does not execute embedded JavaScript on open.
        doc = fitz.open(path)
    except Exception as exc:
        raise ParseError(f"failed to open PDF: {exc}") from exc
    try:
        for i, page in enumerate(doc, start=1):
            text = page.get_text("text") or ""
            if text.strip():
                segments.append(Segment(text=text, page_or_section=f"page {i}"))
    finally:
        doc.close()
    return segments


# --------------------------------------------------------------------------- #
# DOCX (python-docx)
# --------------------------------------------------------------------------- #


def _parse_docx(path: str) -> list[Segment]:
    try:
        import docx  # python-docx
    except ImportError as exc:  # pragma: no cover - dependency guard
        raise ParseError("python-docx is not installed") from exc

    try:
        document = docx.Document(path)
    except Exception as exc:
        raise ParseError(f"failed to open DOCX: {exc}") from exc

    segments: list[Segment] = []
    current_heading = "section: (start)"
    buffer: list[str] = []

    def flush() -> None:
        if buffer:
            joined = "\n".join(buffer).strip()
            if joined:
                segments.append(Segment(text=joined, page_or_section=current_heading))
            buffer.clear()

    for para in document.paragraphs:
        style = (para.style.name if para.style else "") or ""
        text = para.text or ""
        if style.lower().startswith("heading") and text.strip():
            flush()
            current_heading = f"section: {text.strip()}"
            buffer.append(text)
        elif text.strip():
            buffer.append(text)
    flush()

    # Tables become their own segments.
    for t_idx, table in enumerate(document.tables, start=1):
        rows = []
        for row in table.rows:
            cells = [cell.text for cell in row.cells]
            rows.append("\t".join(cells))
        joined = "\n".join(rows).strip()
        if joined:
            segments.append(Segment(text=joined, page_or_section=f"table {t_idx}"))

    if not segments:
        # Empty document — return a single empty-safe segment marker.
        return []
    return segments


# --------------------------------------------------------------------------- #
# TXT / MD
# --------------------------------------------------------------------------- #


def _parse_text(path: str, doc_type: str) -> list[Segment]:
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            raw = fh.read()
    except OSError as exc:
        raise ParseError(f"failed to read text file: {exc}") from exc

    if not raw.strip():
        return []

    if doc_type == "md":
        return _split_markdown(raw)
    return [Segment(text=raw, page_or_section="text")]


def _split_markdown(raw: str) -> list[Segment]:
    """Split markdown on ATX headings (`#`, `##`, ...)."""
    segments: list[Segment] = []
    current_heading = "section: (intro)"
    buffer: list[str] = []

    def flush() -> None:
        if buffer:
            joined = "\n".join(buffer).strip()
            if joined:
                segments.append(Segment(text=joined, page_or_section=current_heading))
            buffer.clear()

    for line in raw.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("#"):
            flush()
            heading = stripped.lstrip("#").strip()
            current_heading = f"section: {heading}" if heading else "section:"
            buffer.append(line)
        else:
            buffer.append(line)
    flush()
    if not segments:
        segments.append(Segment(text=raw, page_or_section="text"))
    return segments
