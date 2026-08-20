"""Retrieval + citation tests: grounded citations and honest not-found."""

from __future__ import annotations

from app import ingest, rag


def _collect(events):
    tokens, citations, done = [], None, False
    for ev in events:
        if ev["type"] == "token":
            tokens.append(ev["text"])
        elif ev["type"] == "citations":
            citations = ev["citations"]
        elif ev["type"] == "done":
            done = True
    return "".join(tokens), citations, done


def test_grounded_answer_has_citations(temp_env, mock_ollama, txt_bytes):
    doc = ingest.ingest_upload("handbook.txt", txt_bytes)
    events = list(rag.answer_stream("chat-1", "What year was the handbook issued?", []))
    text, citations, done = _collect(events)

    assert done
    assert text  # streamed tokens
    assert citations, "expected non-empty citations"
    assert any(c["source_file"] == "handbook.txt" for c in citations)
    assert any(c["doc_id"] == doc.id for c in citations)
    assert all(c["page_or_section"] for c in citations)


def test_not_found_makes_no_generation_call(temp_env, mock_ollama, monkeypatch):
    # Empty store -> no hits -> honest message and NO generation call.
    def _boom(*args, **kwargs):
        raise AssertionError("generate_stream must NOT be called on not-found")

    monkeypatch.setattr(rag.ollama_client, "generate_stream", _boom)

    events = list(rag.answer_stream("chat-empty", "anything at all", []))
    text, citations, done = _collect(events)

    assert done
    assert text == rag.NOT_FOUND_MESSAGE
    assert citations == []
