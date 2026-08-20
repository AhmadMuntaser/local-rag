"""Chat router: the intent-routed entrypoint.

Handles three cases:
  1. ``confirm_job_id`` present -> finalize an edit and return a download URL.
  2. QUESTION -> stream a grounded RAG answer over SSE (tokens then citations).
  3. EDIT_REQUEST -> plan a surgical edit and return a before->after diff + job id
     awaiting confirmation (ambiguous target -> ask the user, never guess).
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sse_starlette.sse import EventSourceResponse

from .. import db, editor, intent, rag
from ..auth import require_session
from ..models import ChatRequest, DocumentOut, EditJobOut
from ..security import new_id

router = APIRouter(tags=["chat"], dependencies=[Depends(require_session)])


def _document_list() -> list[DocumentOut]:
    return [
        DocumentOut(
            id=r["id"],
            filename=r["filename"],
            doc_type=r["doc_type"],
            size_bytes=r["size_bytes"],
            chunk_count=r["chunk_count"],
            created_at=r["created_at"],
        )
        for r in db.list_documents()
    ]


def _ensure_chat(chat_id: str | None) -> str:
    if chat_id and db.get_chat(chat_id):
        return chat_id
    new_chat_id = chat_id or new_id()
    if db.get_chat(new_chat_id) is None:
        db.create_chat(new_chat_id)
    return new_chat_id


def _history(chat_id: str) -> list[dict]:
    from ..config import settings

    return db.list_recent_messages(chat_id, settings.chat_history_turns)


@router.post("/chat")
def chat(req: ChatRequest):
    # Case 1: confirm a pending edit.
    if req.confirm_job_id:
        try:
            out = editor.confirm_edit(req.confirm_job_id)
        except editor.EditError as exc:
            return JSONResponse(status_code=400, content={"error": str(exc)})
        return JSONResponse(content={"type": "edit_confirmed", **out.model_dump()})

    if not req.message or not req.message.strip():
        return JSONResponse(
            status_code=422, content={"error": "message is required for a chat turn"}
        )

    chat_id = _ensure_chat(req.chat_id)
    db.add_message(new_id(), chat_id, "user", req.message)
    history = _history(chat_id)
    documents = _document_list()

    intent_result = intent.classify(req.message, documents, history)

    # Case 3: edit request.
    if intent_result.intent == "EDIT_REQUEST":
        target = req.target_document or intent_result.target_document
        forced = None
        if target:
            forced_result = intent_result.model_copy(update={"target_document": target})
            doc_id, ambiguous = intent.resolve_target(forced_result, documents)
            forced = doc_id
        else:
            doc_id, ambiguous = intent.resolve_target(intent_result, documents)

        doc_id = forced or doc_id
        if ambiguous or not doc_id:
            names = ", ".join(f"{d.filename} (id={d.id})" for d in documents) or "(none)"
            msg = (
                "Which document should I edit? I found more than one possible "
                f"match. Available documents: {names}."
            )
            db.add_message(new_id(), chat_id, "assistant", msg)
            return JSONResponse(
                content={"type": "clarify", "chat_id": chat_id, "message": msg}
            )

        doc_row = db.get_document(doc_id)
        job = editor.plan_edit(doc_row, intent_result.instruction)
        out = EditJobOut(
            job_id=job["id"],
            doc_id=job["doc_id"],
            status=job["status"],
            diff_text=job.get("diff_text"),
            download_url=None,
        )
        summary = (
            f"I prepared an edit for '{doc_row['filename']}'. Review the diff and "
            "confirm to generate the new version."
        )
        db.add_message(new_id(), chat_id, "assistant", summary)
        return JSONResponse(
            content={"type": "edit_plan", "chat_id": chat_id, **out.model_dump()}
        )

    # Case 2: question -> stream SSE.
    def event_gen():
        yield {"event": "chat_id", "data": chat_id}
        for ev in rag.answer_stream(chat_id, req.message, history):
            if ev["type"] == "token":
                yield {"event": "token", "data": ev["text"]}
            elif ev["type"] == "citations":
                yield {"event": "citations", "data": json.dumps(ev["citations"])}
            elif ev["type"] == "done":
                yield {"event": "done", "data": "1"}

    return EventSourceResponse(
        event_gen(),
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
