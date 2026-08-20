"""Deterministic, Unicode-safe text chunking with overlap.

Pure functions (no I/O). Each chunk carries its character range so ingestion
can attach citation metadata. Operates on Python ``str`` (code points), so it
never splits surrogate pairs and handles Arabic + English correctly.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Chunk:
    """A slice of source text with its inclusive-exclusive char range."""

    text: str
    char_start: int
    char_end: int


def chunk_text(text: str, chunk_size: int, overlap: int) -> list[Chunk]:
    """Split ``text`` into overlapping character windows.

    - ``chunk_size``: window size in characters (must be > 0).
    - ``overlap``: characters shared between adjacent windows (0 <= overlap < size).

    Empty/whitespace-only input yields ``[]``. A document shorter than
    ``chunk_size`` yields a single chunk.
    """
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must satisfy 0 <= overlap < chunk_size")

    if not text or not text.strip():
        return []

    n = len(text)
    if n <= chunk_size:
        return [Chunk(text=text, char_start=0, char_end=n)]

    step = chunk_size - overlap
    chunks: list[Chunk] = []
    start = 0
    while start < n:
        end = min(start + chunk_size, n)
        piece = text[start:end]
        if piece.strip():
            chunks.append(Chunk(text=piece, char_start=start, char_end=end))
        if end >= n:
            break
        start += step
    return chunks
