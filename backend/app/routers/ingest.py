"""Ingest router: multi-file upload with per-file success/error results."""

from __future__ import annotations

from fastapi import APIRouter, Depends, UploadFile

from .. import ingest, security
from ..auth import require_session
from ..models import IngestResult

router = APIRouter(tags=["ingest"], dependencies=[Depends(require_session)])


@router.post("/ingest", response_model=list[IngestResult])
async def ingest_files(files: list[UploadFile]) -> list[IngestResult]:
    """Ingest one or more files. A single bad file does not abort the batch."""
    results: list[IngestResult] = []
    for upload in files:
        filename = upload.filename or "upload"
        try:
            raw = await upload.read()
            doc = ingest.ingest_upload(filename, raw)
            results.append(IngestResult(filename=filename, ok=True, document=doc))
        except security.SecurityError as exc:
            results.append(IngestResult(filename=filename, ok=False, error=str(exc)))
        except Exception as exc:  # noqa: BLE001 - report per-file, keep batch alive
            results.append(IngestResult(filename=filename, ok=False, error=str(exc)))
        finally:
            await upload.close()
    return results
