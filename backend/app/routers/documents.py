"""Documents router: list / preview / delete-with-cascade."""

from __future__ import annotations

import os

from fastapi import APIRouter, Depends, HTTPException

from .. import db, parsers, security, vectorstore
from ..auth import require_session
from ..models import DocumentOut, PreviewOut

router = APIRouter(tags=["documents"], dependencies=[Depends(require_session)])

_PREVIEW_LIMIT = 20000


@router.get("/documents", response_model=list[DocumentOut])
def list_documents() -> list[DocumentOut]:
    return [
        DocumentOut(
            id=row["id"],
            filename=row["filename"],
            doc_type=row["doc_type"],
            size_bytes=row["size_bytes"],
            chunk_count=row["chunk_count"],
            created_at=row["created_at"],
        )
        for row in db.list_documents()
    ]


@router.get("/documents/{doc_id}/preview", response_model=PreviewOut)
def preview_document(doc_id: str) -> PreviewOut:
    row = db.get_document(doc_id)
    if row is None:
        raise HTTPException(status_code=404, detail="document not found")
    # Re-validate the stored path against the originals dir.
    from ..config import settings

    safe_path = security.safe_join(settings.originals_dir, os.path.basename(row["stored_path"]))
    try:
        text = parsers.extract_full_text(safe_path, row["doc_type"])
    except parsers.ParseError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    truncated = len(text) > _PREVIEW_LIMIT
    return PreviewOut(
        id=row["id"],
        filename=row["filename"],
        text=text[:_PREVIEW_LIMIT],
        truncated=truncated,
    )


@router.delete("/documents/{doc_id}", status_code=204)
def delete_document(doc_id: str) -> None:
    row = db.get_document(doc_id)
    if row is None:
        raise HTTPException(status_code=404, detail="document not found")

    from ..config import settings

    errors: list[str] = []

    # 1. Vectors.
    try:
        vectorstore.delete_by_doc(doc_id)
    except Exception as exc:  # noqa: BLE001
        errors.append(f"vectors: {exc}")

    # 2. On-disk original (path-traversal safe).
    try:
        safe_path = security.safe_join(settings.originals_dir, os.path.basename(row["stored_path"]))
        if os.path.exists(safe_path):
            os.remove(safe_path)
    except Exception as exc:  # noqa: BLE001
        errors.append(f"file: {exc}")

    # 3. SQLite row.
    try:
        db.delete_document(doc_id)
    except Exception as exc:  # noqa: BLE001
        errors.append(f"db: {exc}")

    if errors:
        raise HTTPException(status_code=500, detail="; ".join(errors))
