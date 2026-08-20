# Conditional Documentation Index

Docs in this directory are "conditional" — read the linked file only when
working on the area it covers, rather than loading all of `docs/` up front.

| Doc | Read when... |
|---|---|
| [feature-ea230f17-local-rag-dashboard.md](feature-ea230f17-local-rag-dashboard.md) | Working on the RAG dashboard backend (`backend/app/**`), frontend (`frontend/src/**`), ingestion, retrieval/citations, the intent router, or the DOCX/TXT/PDF edit-and-regenerate engine (`app/editor.py`). Covers architecture, `.env` configuration, security invariants (magic-byte validation, path-traversal guards, auth), and how the mocked-Ollama test suite is structured. |
