"""SQLite metadata layer.

Connection helper + idempotent schema init + thin, fully parameterized CRUD
helpers. No ORM, no decorators. Callers own cross-store cascade (vectors + FS).
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import Any

from .config import settings


def _now() -> str:
    """UTC ISO-8601 timestamp string."""
    return datetime.now(timezone.utc).isoformat()


def get_conn() -> sqlite3.Connection:
    """Return a new SQLite connection.

    Uses ``sqlite3.Row`` row factory and enables foreign-key enforcement. A
    connection-per-request/operation pattern keeps things thread-safe.
    """
    settings.ensure_dirs()
    conn = sqlite3.connect(settings.db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


_SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id           TEXT PRIMARY KEY,
    filename     TEXT NOT NULL,
    doc_type     TEXT NOT NULL,
    size_bytes   INTEGER NOT NULL,
    chunk_count  INTEGER NOT NULL DEFAULT 0,
    stored_path  TEXT NOT NULL,
    created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chats (
    id          TEXT PRIMARY KEY,
    title       TEXT,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id             TEXT PRIMARY KEY,
    chat_id        TEXT NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
    role           TEXT NOT NULL,
    content        TEXT NOT NULL,
    citations_json TEXT,
    created_at     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS edit_jobs (
    id           TEXT PRIMARY KEY,
    doc_id       TEXT NOT NULL REFERENCES documents(id),
    status       TEXT NOT NULL,
    instruction  TEXT NOT NULL,
    diff_text    TEXT,
    output_path  TEXT,
    created_at   TEXT NOT NULL,
    confirmed_at TEXT
);
"""


def init_db() -> None:
    """Create all tables idempotently."""
    conn = get_conn()
    try:
        conn.executescript(_SCHEMA)
        conn.commit()
    finally:
        conn.close()


# --------------------------------------------------------------------------- #
# Documents
# --------------------------------------------------------------------------- #


def insert_document(
    doc_id: str,
    filename: str,
    doc_type: str,
    size_bytes: int,
    chunk_count: int,
    stored_path: str,
) -> dict[str, Any]:
    conn = get_conn()
    try:
        created_at = _now()
        conn.execute(
            "INSERT INTO documents "
            "(id, filename, doc_type, size_bytes, chunk_count, stored_path, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (doc_id, filename, doc_type, size_bytes, chunk_count, stored_path, created_at),
        )
        conn.commit()
    finally:
        conn.close()
    return {
        "id": doc_id,
        "filename": filename,
        "doc_type": doc_type,
        "size_bytes": size_bytes,
        "chunk_count": chunk_count,
        "stored_path": stored_path,
        "created_at": created_at,
    }


def get_document(doc_id: str) -> dict[str, Any] | None:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
    finally:
        conn.close()
    return dict(row) if row else None


def list_documents() -> list[dict[str, Any]]:
    conn = get_conn()
    try:
        rows = conn.execute("SELECT * FROM documents ORDER BY created_at DESC").fetchall()
    finally:
        conn.close()
    return [dict(r) for r in rows]


def delete_document(doc_id: str) -> dict[str, Any] | None:
    """Delete a document row and return it (so the caller can cascade FS/vectors)."""
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        if row is None:
            return None
        conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
        conn.commit()
    finally:
        conn.close()
    return dict(row)


# --------------------------------------------------------------------------- #
# Chats & messages
# --------------------------------------------------------------------------- #


def create_chat(chat_id: str, title: str | None = None) -> dict[str, Any]:
    conn = get_conn()
    try:
        created_at = _now()
        conn.execute(
            "INSERT INTO chats (id, title, created_at) VALUES (?, ?, ?)",
            (chat_id, title, created_at),
        )
        conn.commit()
    finally:
        conn.close()
    return {"id": chat_id, "title": title, "created_at": created_at}


def get_chat(chat_id: str) -> dict[str, Any] | None:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM chats WHERE id = ?", (chat_id,)).fetchone()
    finally:
        conn.close()
    return dict(row) if row else None


def add_message(
    message_id: str,
    chat_id: str,
    role: str,
    content: str,
    citations_json: str | None = None,
) -> dict[str, Any]:
    conn = get_conn()
    try:
        created_at = _now()
        conn.execute(
            "INSERT INTO messages (id, chat_id, role, content, citations_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (message_id, chat_id, role, content, citations_json, created_at),
        )
        conn.commit()
    finally:
        conn.close()
    return {
        "id": message_id,
        "chat_id": chat_id,
        "role": role,
        "content": content,
        "citations_json": citations_json,
        "created_at": created_at,
    }


def list_recent_messages(chat_id: str, limit: int) -> list[dict[str, Any]]:
    """Return up to ``limit`` most-recent messages, oldest-first."""
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT * FROM messages WHERE chat_id = ? ORDER BY created_at DESC LIMIT ?",
            (chat_id, limit),
        ).fetchall()
    finally:
        conn.close()
    return [dict(r) for r in reversed(rows)]


# --------------------------------------------------------------------------- #
# Edit jobs
# --------------------------------------------------------------------------- #


def create_edit_job(
    job_id: str,
    doc_id: str,
    status: str,
    instruction: str,
    diff_text: str | None = None,
) -> dict[str, Any]:
    conn = get_conn()
    try:
        created_at = _now()
        conn.execute(
            "INSERT INTO edit_jobs (id, doc_id, status, instruction, diff_text, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (job_id, doc_id, status, instruction, diff_text, created_at),
        )
        conn.commit()
    finally:
        conn.close()
    return get_edit_job(job_id)  # type: ignore[return-value]


def get_edit_job(job_id: str) -> dict[str, Any] | None:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM edit_jobs WHERE id = ?", (job_id,)).fetchone()
    finally:
        conn.close()
    return dict(row) if row else None


def update_edit_job(job_id: str, **fields: Any) -> dict[str, Any] | None:
    """Update allowed columns on an edit job (parameterized)."""
    allowed = {"status", "diff_text", "output_path", "confirmed_at"}
    updates = {k: v for k, v in fields.items() if k in allowed}
    if not updates:
        return get_edit_job(job_id)
    set_clause = ", ".join(f"{k} = ?" for k in updates)
    params = list(updates.values()) + [job_id]
    conn = get_conn()
    try:
        conn.execute(f"UPDATE edit_jobs SET {set_clause} WHERE id = ?", params)
        conn.commit()
    finally:
        conn.close()
    return get_edit_job(job_id)
