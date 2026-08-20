"""Shared pytest fixtures: temp DATA_DIR, initialized DB, mocked Ollama, samples.

Every fixture keeps tests fully offline — no live Ollama, no network.
"""

from __future__ import annotations

import hashlib
from io import BytesIO

import pytest


@pytest.fixture
def temp_env(tmp_path, monkeypatch):
    """Point DATA_DIR at a temp dir and (re)initialize storage."""
    from app import db, vectorstore
    from app.config import settings

    monkeypatch.setattr(settings, "data_dir", str(tmp_path / "data"))
    vectorstore.reset_client()
    settings.ensure_dirs()
    db.init_db()
    yield settings
    vectorstore.reset_client()


def _fake_embed(texts):
    """Deterministic 16-dim vectors from a hash (stable across calls)."""
    out = []
    for t in texts:
        h = hashlib.sha256(t.encode("utf-8")).digest()
        out.append([b / 255.0 for b in h[:16]])
    return out


@pytest.fixture
def mock_ollama(monkeypatch):
    """Monkeypatch every Ollama entrypoint so no live model is required."""
    from app import intent as intent_mod
    from app import ollama_client, rag

    monkeypatch.setattr(ollama_client, "embed", _fake_embed)
    monkeypatch.setattr(rag.ollama_client, "embed", _fake_embed)
    monkeypatch.setattr(intent_mod.ollama_client, "embed", _fake_embed)

    def _generate(*args, **kwargs):
        return "mocked response"

    def _generate_stream(*args, **kwargs):
        yield from ["Here ", "is ", "the ", "answer."]

    def _connectivity():
        return {
            "reachable": True,
            "models": ["qwen3:14b", "bge-m3"],
            "gen_present": True,
            "embed_present": True,
        }

    for mod in (ollama_client, rag.ollama_client, intent_mod.ollama_client):
        monkeypatch.setattr(mod, "generate", _generate)
        monkeypatch.setattr(mod, "generate_stream", _generate_stream)
        monkeypatch.setattr(mod, "check_connectivity", _connectivity)

    return ollama_client


def make_docx_bytes(paragraphs=None, with_intro=True) -> bytes:
    """Build a small valid DOCX containing '2025' and an 'Introduction' heading."""
    import docx

    document = docx.Document()
    document.add_heading("Policy Document", level=1)
    if with_intro:
        document.add_heading("Introduction", level=2)
        document.add_paragraph("This document was published in 2025 for all staff.")
    document.add_heading("Details", level=2)
    for p in paragraphs or ["The effective date is 2025-01-01."]:
        document.add_paragraph(p)
    buf = BytesIO()
    document.save(buf)
    return buf.getvalue()


def make_txt_bytes() -> bytes:
    text = (
        "Introduction\n"
        "This handbook was issued in 2025.\n\n"
        "Details\n"
        "All rules take effect in 2025.\n"
    )
    return text.encode("utf-8")


@pytest.fixture
def docx_bytes():
    return make_docx_bytes()


@pytest.fixture
def txt_bytes():
    return make_txt_bytes()


@pytest.fixture
def client(temp_env, mock_ollama):
    """Authenticated FastAPI TestClient."""
    from fastapi.testclient import TestClient

    from app.main import app

    tc = TestClient(app)
    resp = tc.post("/auth/login", json={"password": temp_env.app_password})
    assert resp.status_code == 200
    return tc
