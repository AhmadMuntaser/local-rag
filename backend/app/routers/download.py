"""Download router: fetch a completed regenerated file."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from .. import db, editor
from ..auth import require_session

router = APIRouter(tags=["download"], dependencies=[Depends(require_session)])

_MEDIA_TYPES = {
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pdf": "application/pdf",
    ".txt": "text/plain",
    ".md": "text/markdown",
}


@router.get("/download/{job_id}")
def download(job_id: str) -> FileResponse:
    job = db.get_edit_job(job_id)
    if job is None or job["status"] != "completed":
        raise HTTPException(status_code=404, detail="no completed edit job for this id")

    try:
        path = editor.output_path_for(job_id)
    except editor.EditError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    filename = editor.download_filename(job_id)
    import os

    media_type = _MEDIA_TYPES.get(os.path.splitext(path)[1], "application/octet-stream")
    return FileResponse(path, media_type=media_type, filename=filename)
