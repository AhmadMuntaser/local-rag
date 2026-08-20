# Local, Privacy-Preserving RAG Dashboard

A fully local Retrieval-Augmented-Generation dashboard you run on your own
machine against a locally installed [Ollama](https://ollama.com). Upload
PDF / DOCX / TXT / MD documents, chat with **grounded citations**, and — the
headline capability — ask the assistant to **edit and regenerate the original
document** (preserving formatting) through a diff-confirm flow.

Everything runs on `127.0.0.1`. The **only** outbound network call is to your
local Ollama at `localhost:11434`. No telemetry, no external APIs, no data
leaves your machine.

---

## Architecture

```
                       ┌──────────────────────────────────────────┐
  Browser (127.0.0.1)  │  React + Vite + TypeScript + Tailwind     │
     :5173  ───────────▶  streaming chat · doc sidebar · diff modal│
                       └───────────────┬──────────────────────────┘
                                       │  fetch (cookies, SSE)
                       ┌───────────────▼──────────────────────────┐
   FastAPI  :9100      │  /health /auth /ingest /chat /documents    │
  (127.0.0.1)          │  intent router → RAG stream | edit job     │
                       └───┬───────────┬───────────┬───────────────┘
                           │           │           │
                    ┌──────▼───┐ ┌─────▼─────┐ ┌───▼─────────────┐
                    │ SQLite   │ │  ChromaDB │ │  Filesystem      │
                    │ metadata │ │ (vectors) │ │ originals/outputs│
                    └──────────┘ └───────────┘ └─────────────────┘
                                       │
                              ┌────────▼─────────┐
                              │  Ollama          │  ← only external target
                              │  localhost:11434 │
                              └──────────────────┘
```

The RAG pipeline is intentionally **thin and raw** (direct ChromaDB + Ollama
HTTP — no LlamaIndex) so the edit path stays completely separate from the
vector store. **Edits always operate on the preserved original file, never on
retrieved chunks.**

---

## Capabilities

1. **Ingestion** — magic-byte type validation, size caps, filename
   sanitization; the untouched original is stored byte-for-byte.
2. **Grounded chat** — top-k retrieval with a similarity floor; the assistant
   **refuses to answer** (honest "not found in your documents") when nothing
   relevant is retrieved, instead of hallucinating.
3. **Citations** — every answer names its `source_file` + `page_or_section`.
4. **Library management** — list, preview, delete (cascades to vectors + file).
5. **Edit-and-regenerate** — surgical edits to DOCX / TXT / MD (and PDF via
   LibreOffice), a before→after diff, and a confirm step before producing a
   downloadable versioned file.
6. **Security-first** — loopback binding, single-user auth, path-traversal
   guards on every filesystem op, parameterized SQL, Pydantic validation,
   `.env`-only config.

---

## Prerequisites

- **Python 3.11+**
- **Node 18+**
- **Ollama** installed and running at `http://localhost:11434`
- **LibreOffice** (optional) — only needed for editing **PDF** documents

### Pull the models

The defaults below are configurable via `.env` (`GEN_MODEL` / `EMBED_MODEL`);
nothing is hardcoded.

```bash
ollama pull qwen3:14b   # generation model (GEN_MODEL)
ollama pull bge-m3      # embedding model  (EMBED_MODEL)
```

---

## Setup

```bash
cp .env.example .env
# Edit .env: set a strong APP_PASSWORD and a random SESSION_SECRET.
make setup
```

`make setup` creates a Python venv, installs backend + frontend dependencies,
and copies `.env.example` to `.env` if it does not already exist.

---

## Run

```bash
make dev
```

- UI:  http://127.0.0.1:5173
- API: http://127.0.0.1:9100  (`GET /health` shows Ollama connectivity)

Or with Docker (Ollama still runs on the host):

```bash
docker compose up --build
```

Seed a couple of sample documents (no live Ollama needed):

```bash
make seed   # runs: python -m scripts.seed --mock-embeddings
```

---

## How the edit-and-regenerate flow works

This is the hardest capability and the reason the edit path is kept separate
from retrieval.

1. **Intent routing** — every chat turn is classified by the LLM as a
   `QUESTION` or an `EDIT_REQUEST` (strict JSON classifier). Questions go to the
   RAG stream; edits go to the edit engine. If the target document is ambiguous
   (no or multiple matches) the assistant **asks which document** rather than
   guessing.
2. **Surgical edit of the preserved original** — the engine opens the stored
   **original** file (never reconstructs it from chunks):
   - **DOCX** — find/replace is applied across runs preserving formatting; a
     "rewrite the introduction" instruction sends **only that section's text**
     to the LLM asking for *replacement text only*, which is inserted
     programmatically. The LLM never emits the whole file.
   - **TXT / MD** — direct transforms / section rewrites.
   - **PDF** — converted to DOCX, edited, and exported back to PDF via
     LibreOffice (`soffice --headless`). **PDF editing is lossy** and layout may
     shift; DOCX/TXT/MD are the high-fidelity paths. If LibreOffice is not
     installed the job reports a clear limitation instead of failing silently.
3. **Diff** — a human-readable before→after unified diff is generated and shown
   in a modal. **Nothing is written to the original.**
4. **Confirm** — only after you click *Confirm* is a **versioned regenerated
   file** written to `outputs/`, downloadable at `/download/{job_id}`.
5. **Optional re-ingest** — download the new version and re-upload it to index
   it as a new document.

---

## Testing

All backend tests **mock Ollama** (embeddings, generation, streaming,
connectivity) — no live model and no network are required.

```bash
cd backend && pytest -q
```

Covered: ingestion + original-preservation, retrieval-with-citation + honest
not-found, and the full DOCX edit → diff → confirm → download flow.

For the browser end-to-end flow (which *does* require a live Ollama with the
models pulled), see `.claude/commands/e2e/test_edit_and_regenerate.md`.

---

## Security & privacy

- All services bind to `127.0.0.1`; Docker publishes only to loopback.
- The single permitted outbound target is the local Ollama.
- Single-user password auth with a signed, HttpOnly session cookie.
- Uploads validated by magic bytes (not extension), size-capped, and
  filename-sanitized; files are stored under generated ids, never user paths.
- Every filesystem operation is path-traversal-checked; all SQL is
  parameterized. No telemetry (ChromaDB anonymized telemetry is disabled).
- Secrets (`APP_PASSWORD`, `SESSION_SECRET`) come from `.env` only.
