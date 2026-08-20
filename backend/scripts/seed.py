"""Seed the app with a couple of sample documents for a quick demo.

Run from ``backend/``::

    python -m scripts.seed --mock-embeddings

With ``--mock-embeddings`` deterministic fake vectors are injected, so seeding
works with NO live Ollama. Without the flag, if Ollama is unreachable the script
prints a message and skips embedding-dependent steps rather than crashing.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from io import BytesIO

# Allow ``python scripts/seed.py`` as well as ``python -m scripts.seed``.
if __package__ in (None, ""):
    import os

    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import db, ingest, ollama_client  # noqa: E402
from app.config import settings  # noqa: E402

_SAMPLE_TXT = (
    "Company Travel Policy\n\n"
    "Introduction\n"
    "This policy was last reviewed in 2025 and applies to all employees.\n\n"
    "Reimbursement\n"
    "Employees may claim travel expenses within 30 days.\n"
)

_SAMPLE_MD = (
    "# Security Guidelines\n\n"
    "## Introduction\n"
    "These guidelines were updated in 2025.\n\n"
    "## Passwords\n"
    "Use a password manager and unique passwords.\n"
)


def _fake_embed(texts: list[str]) -> list[list[float]]:
    """Deterministic 16-dim vectors derived from a hash of each text."""
    vectors: list[list[float]] = []
    for t in texts:
        h = hashlib.sha256(t.encode("utf-8")).digest()
        vectors.append([b / 255.0 for b in h[:16]])
    return vectors


def _build_docx_bytes() -> bytes:
    import docx

    document = docx.Document()
    document.add_heading("Annual Report", level=1)
    document.add_heading("Introduction", level=2)
    document.add_paragraph("This report covers the fiscal year 2025.")
    document.add_heading("Summary", level=2)
    document.add_paragraph("Revenue grew steadily throughout 2025.")
    buf = BytesIO()
    document.save(buf)
    return buf.getvalue()


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed sample documents")
    parser.add_argument(
        "--mock-embeddings",
        action="store_true",
        help="inject deterministic fake embeddings (no live Ollama needed)",
    )
    args = parser.parse_args()

    settings.ensure_dirs()
    db.init_db()

    if args.mock_embeddings:
        ollama_client.embed = _fake_embed  # type: ignore[assignment]
        print("Using mocked embeddings (no live Ollama required).")
    else:
        info = ollama_client.check_connectivity()
        if not info["reachable"]:
            print(
                "Ollama is not reachable; re-run with --mock-embeddings to seed "
                "without a live model. Skipping."
            )
            return 0

    samples = [
        ("travel_policy.txt", _SAMPLE_TXT.encode("utf-8")),
        ("security_guidelines.md", _SAMPLE_MD.encode("utf-8")),
        ("annual_report.docx", _build_docx_bytes()),
    ]

    for filename, raw in samples:
        doc = ingest.ingest_upload(filename, raw)
        print(f"seeded {doc.filename} (id={doc.id}, chunks={doc.chunk_count})")

    print("Seeding complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
