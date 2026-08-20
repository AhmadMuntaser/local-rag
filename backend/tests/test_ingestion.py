"""Ingestion pipeline tests: preservation invariant, magic bytes, size cap."""

from __future__ import annotations

import pytest

from app import db, ingest, security, vectorstore


def test_ingest_txt_and_docx_preserves_original(temp_env, mock_ollama, txt_bytes, docx_bytes):
    txt_doc = ingest.ingest_upload("handbook.txt", txt_bytes)
    docx_doc = ingest.ingest_upload("policy.docx", docx_bytes)

    for doc, raw in ((txt_doc, txt_bytes), (docx_doc, docx_bytes)):
        row = db.get_document(doc.id)
        assert row is not None
        assert doc.chunk_count > 0
        # chunk_count matches the vector store.
        assert doc.chunk_count == vectorstore.count_by_doc(doc.id)
        # Original bytes are byte-identical to the input.
        with open(row["stored_path"], "rb") as fh:
            assert fh.read() == raw


def test_ingest_rejects_renamed_unsupported_file(temp_env, mock_ollama):
    # An executable/binary blob renamed to .txt must be rejected by magic bytes.
    bogus = b"\x7fELF\x02\x01\x01\x00" + b"\x00" * 64
    with pytest.raises(security.UnsupportedFileType):
        ingest.ingest_upload("evil.txt", bogus)


def test_ingest_enforces_size_cap(temp_env, mock_ollama, monkeypatch):
    monkeypatch.setattr(temp_env, "max_upload_mb", 1)
    too_big = ("a" * (2 * 1024 * 1024)).encode("utf-8")
    with pytest.raises(security.FileTooLarge):
        ingest.ingest_upload("big.txt", too_big)
