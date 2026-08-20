"""RAG retrieval, grounded prompting, and streaming with honest not-found.

Chroma returns cosine *distance*; similarity is ``1 - distance``. A hit is kept
only when its similarity >= ``SIMILARITY_FLOOR``. If nothing passes the floor
the assistant returns a fixed honest message and makes NO generation call.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

from . import db, ollama_client, vectorstore
from .config import settings
from .models import Citation
from .security import new_id

NOT_FOUND_MESSAGE = (
    "I couldn't find anything relevant to that in your documents, so I won't "
    "guess. Try rephrasing, or upload a document that covers this topic."
)

_SYSTEM_PROMPT = (
    "You are a careful assistant answering ONLY from the provided context. "
    "If the context does not contain the answer, say you don't know. "
    "Never invent facts. When you use a passage, cite it inline as "
    "[source_file — page_or_section]. Be concise and accurate."
)


def _distance_to_similarity(distance: float) -> float:
    """Convert cosine distance in [0, 2] to a similarity score in [-1, 1]."""
    return 1.0 - distance


def retrieve(query: str, top_k: int, floor: float) -> list[dict[str, Any]]:
    """Embed the query, search Chroma, and keep hits above the similarity floor.

    Returns hit dicts augmented with ``similarity`` and a :class:`Citation`.
    """
    embeddings = ollama_client.embed([query])
    if not embeddings:
        return []
    hits = vectorstore.query(embeddings[0], top_k)
    kept: list[dict[str, Any]] = []
    for hit in hits:
        similarity = _distance_to_similarity(hit.get("distance", 1.0))
        if similarity < floor:
            continue
        md = hit.get("metadata") or {}
        hit["similarity"] = similarity
        hit["citation"] = Citation(
            doc_id=md.get("doc_id", ""),
            source_file=md.get("source_file", "unknown"),
            page_or_section=md.get("page_or_section", ""),
            char_range=md.get("char_range", ""),
            score=round(similarity, 4),
        )
        kept.append(hit)
    return kept


def build_messages(
    query: str,
    hits: list[dict[str, Any]],
    history: list[dict[str, Any]] | None = None,
) -> list[dict[str, str]]:
    """Assemble chat messages: system + recent history + grounded user turn."""
    messages: list[dict[str, str]] = [{"role": "system", "content": _SYSTEM_PROMPT}]

    for msg in history or []:
        role = msg.get("role", "user")
        if role in ("user", "assistant"):
            messages.append({"role": role, "content": msg.get("content", "")})

    context_blocks = []
    for i, hit in enumerate(hits, start=1):
        cite = hit["citation"]
        context_blocks.append(
            f"[{i}] ({cite.source_file} — {cite.page_or_section})\n{hit.get('document', '')}"
        )
    context = "\n\n".join(context_blocks) if context_blocks else "(no context)"

    messages.append(
        {
            "role": "user",
            "content": (
                f"Context:\n{context}\n\n"
                f"Question: {query}\n\n"
                "Answer using ONLY the context above and cite your sources."
            ),
        }
    )
    return messages


def answer_stream(
    chat_id: str,
    query: str,
    history: list[dict[str, Any]] | None = None,
) -> Iterator[dict[str, Any]]:
    """Yield streaming events for a question.

    Event shapes:
      - ``{"type": "token", "text": str}``
      - ``{"type": "citations", "citations": [Citation.model_dump(), ...]}``
      - ``{"type": "done"}``

    Persists the final assistant message + citations JSON to SQLite.
    """
    hits = retrieve(query, settings.top_k, settings.similarity_floor)

    if not hits:
        # Honest not-found: NO model call, NO hallucination.
        yield {"type": "token", "text": NOT_FOUND_MESSAGE}
        yield {"type": "citations", "citations": []}
        _persist_assistant(chat_id, NOT_FOUND_MESSAGE, [])
        yield {"type": "done"}
        return

    messages = build_messages(query, hits, history)
    buffer_parts: list[str] = []
    for delta in ollama_client.generate_stream(messages=messages):
        buffer_parts.append(delta)
        yield {"type": "token", "text": delta}

    citations = [hit["citation"] for hit in hits]
    citations_payload = [c.model_dump() for c in citations]
    yield {"type": "citations", "citations": citations_payload}

    _persist_assistant(chat_id, "".join(buffer_parts), citations_payload)
    yield {"type": "done"}


def _persist_assistant(chat_id: str, content: str, citations_payload: list[dict[str, Any]]) -> None:
    if db.get_chat(chat_id) is None:
        db.create_chat(chat_id)
    db.add_message(
        message_id=new_id(),
        chat_id=chat_id,
        role="assistant",
        content=content,
        citations_json=json.dumps(citations_payload, ensure_ascii=False),
    )
