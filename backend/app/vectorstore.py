"""Persistent ChromaDB wrapper (no LlamaIndex).

We embed via Ollama and store precomputed embeddings; Chroma is used purely as
a vector index. Distances are cosine. Convert to similarity via ``1 - distance``
before comparing to ``SIMILARITY_FLOOR`` (see :mod:`app.rag`).
"""

from __future__ import annotations

from typing import Any

from .config import settings

_COLLECTION_NAME = "documents"
_client = None  # lazily-initialized module singleton


def _get_client():
    global _client
    if _client is None:
        import chromadb
        from chromadb.config import Settings as ChromaSettings

        settings.ensure_dirs()
        _client = chromadb.PersistentClient(
            path=settings.chroma_dir,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
    return _client


def get_collection():
    """Return (creating if needed) the persistent ``documents`` collection.

    ``hnsw:space=cosine`` makes ``query`` return cosine distances.
    """
    client = _get_client()
    return client.get_or_create_collection(
        name=_COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def add_chunks(
    doc_id: str,
    ids: list[str],
    embeddings: list[list[float]],
    documents: list[str],
    metadatas: list[dict[str, Any]],
) -> None:
    """Store chunk text + per-chunk metadata with precomputed embeddings."""
    if not ids:
        return
    # Ensure doc_id is present in every metadata record for cascade deletes.
    for md in metadatas:
        md.setdefault("doc_id", doc_id)
    col = get_collection()
    col.add(ids=ids, embeddings=embeddings, documents=documents, metadatas=metadatas)


def query(
    embedding: list[float],
    top_k: int,
    where: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Query nearest chunks. Returns a list of hit dicts.

    Each hit: ``{id, document, metadata, distance}`` (cosine distance).
    """
    col = get_collection()
    kwargs: dict[str, Any] = {
        "query_embeddings": [embedding],
        "n_results": top_k,
        "include": ["documents", "metadatas", "distances"],
    }
    if where:
        kwargs["where"] = where
    res = col.query(**kwargs)

    hits: list[dict[str, Any]] = []
    ids = (res.get("ids") or [[]])[0]
    docs = (res.get("documents") or [[]])[0]
    metas = (res.get("metadatas") or [[]])[0]
    dists = (res.get("distances") or [[]])[0]
    for i in range(len(ids)):
        hits.append(
            {
                "id": ids[i],
                "document": docs[i] if i < len(docs) else "",
                "metadata": metas[i] if i < len(metas) else {},
                "distance": dists[i] if i < len(dists) else 1.0,
            }
        )
    return hits


def delete_by_doc(doc_id: str) -> None:
    """Delete all vectors belonging to ``doc_id`` (cascade support)."""
    col = get_collection()
    col.delete(where={"doc_id": doc_id})


def count_by_doc(doc_id: str) -> int:
    """Return the number of vectors stored for ``doc_id``."""
    col = get_collection()
    res = col.get(where={"doc_id": doc_id}, include=[])
    return len(res.get("ids", []))


def reset_client() -> None:
    """Drop the cached client (used by tests to rebind DATA_DIR)."""
    global _client
    _client = None
