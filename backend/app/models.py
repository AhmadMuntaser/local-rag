"""Pydantic v2 request/response schemas.

These validate every input and shape every output. No side effects on import.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    password: str = Field(..., min_length=1, max_length=512)


class LoginResponse(BaseModel):
    ok: bool


class MeResponse(BaseModel):
    authenticated: bool


class DocumentOut(BaseModel):
    id: str
    filename: str
    doc_type: str
    size_bytes: int
    chunk_count: int
    created_at: str


class PreviewOut(BaseModel):
    id: str
    filename: str
    text: str
    truncated: bool


class Citation(BaseModel):
    doc_id: str
    source_file: str
    page_or_section: str
    char_range: str
    score: float


class ChatRequest(BaseModel):
    chat_id: str | None = None
    # Optional so a confirm-only request (confirm_job_id) need not carry a message.
    message: str | None = Field(default=None, max_length=8000)
    target_document: str | None = None
    confirm_job_id: str | None = None


class IntentResult(BaseModel):
    intent: Literal["QUESTION", "EDIT_REQUEST"]
    target_document: str | None = None
    instruction: str = ""


class EditJobOut(BaseModel):
    job_id: str
    doc_id: str
    status: str
    diff_text: str | None = None
    download_url: str | None = None


class IngestResult(BaseModel):
    """Per-file ingestion outcome (partial-failure friendly)."""

    filename: str
    ok: bool
    document: DocumentOut | None = None
    error: str | None = None


class HealthOut(BaseModel):
    status: str
    ollama_reachable: bool
    gen_model: str
    embed_model: str
    models_present: dict[str, bool]
