"""Ingestion pipeline: upload -> validate -> store original -> parse -> chunk ->
embed -> persist to Chroma + SQLite.

The original file is written byte-for-byte to a GENERATED path (never a
user-provided one) and must remain byte-identical — the edit capability depends
on it. Ollama embedding is behind :mod:`app.ollama_client` so tests can mock it.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from typing import Any

from . import db, ollama_client, parsers, security, vectorstore
from .chunking import chunk_text
from .config import settings
from .models import DocumentOut

ProgressHook = Callable[[dict[str, Any]], None]

_EXT_BY_TYPE = {"pdf": ".pdf", "docx": ".docx", "txt": ".txt", "md": ".md"}


def _emit(hook: ProgressHook | None, stage: str, **extra: Any) -> None:
    if hook is not None:
        hook({"stage": stage, **extra})


def ingest_upload(
    filename: str,
    raw_bytes: bytes,
    progress: ProgressHook | None = None,
) -> DocumentOut:
    """Validate and ingest a single uploaded file, returning its metadata."""
    settings.ensure_dirs()

    # 1. Type detection by magic bytes (extension is untrusted).
    _emit(progress, "validating", filename=filename)
    mime = security.detect_mime(raw_bytes)
    # Refine txt vs md using the (sanitized) extension for labelling only.
    if mime == "txt" and filename.lower().endswith(".md"):
        mime = "md"
    if not security.is_allowed(mime):
        raise security.UnsupportedFileType(f"unsupported or undetectable file type: {filename!r}")

    # 2. Size cap.
    security.enforce_size(len(raw_bytes), settings.max_upload_mb)

    # 3. Store the original verbatim at a generated path.
    doc_id = security.new_id()
    safe_name = security.sanitize_filename(filename)
    ext = _EXT_BY_TYPE.get(mime, os.path.splitext(safe_name)[1] or ".bin")
    stored_path = security.safe_join(settings.originals_dir, doc_id + ext)
    _emit(progress, "storing", doc_id=doc_id)
    with open(stored_path, "wb") as fh:
        fh.write(raw_bytes)

    # 4. Parse -> segments -> chunks with citation metadata.
    _emit(progress, "parsing", doc_id=doc_id)
    segments = parsers.parse(stored_path, mime)

    ids: list[str] = []
    texts: list[str] = []
    metadatas: list[dict[str, Any]] = []
    for seg in segments:
        chunks = chunk_text(seg.text, settings.chunk_size, settings.chunk_overlap)
        for ch in chunks:
            chunk_id = security.new_id()
            ids.append(chunk_id)
            texts.append(ch.text)
            metadatas.append(
                {
                    "doc_id": doc_id,
                    "source_file": safe_name,
                    "page_or_section": seg.page_or_section,
                    "char_range": f"{ch.char_start}-{ch.char_end}",
                }
            )

    # 5. Embed + persist to Chroma (skip if the document produced no chunks).
    if texts:
        _emit(progress, "embedding", doc_id=doc_id, chunks=len(texts))
        embeddings = ollama_client.embed(texts)
        vectorstore.add_chunks(doc_id, ids, embeddings, texts, metadatas)

    # 6. Persist SQLite row.
    _emit(progress, "indexing", doc_id=doc_id)
    row = db.insert_document(
        doc_id=doc_id,
        filename=safe_name,
        doc_type=mime,
        size_bytes=len(raw_bytes),
        chunk_count=len(texts),
        stored_path=stored_path,
    )

    _emit(progress, "done", doc_id=doc_id, chunk_count=len(texts))
    return DocumentOut(
        id=row["id"],
        filename=row["filename"],
        doc_type=row["doc_type"],
        size_bytes=row["size_bytes"],
        chunk_count=row["chunk_count"],
        created_at=row["created_at"],
    )
