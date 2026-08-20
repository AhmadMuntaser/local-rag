# Local, Privacy-Preserving RAG Dashboard

- **ADW ID:** `ea230f17`
- **Spec:** `specs/build-a-fully-local-privacy-preserving-r-488b4cfb.md`
- **Status:** Implemented, all validation commands pass (see spec's "Validation Results" section)

## Overview

A fully local RAG dashboard: upload PDF/DOCX/TXT/MD documents, chat with
grounded citations, and — the headline capability — ask the assistant to
**edit and regenerate the original document** (not the vector chunks) through
an intent-routed, diff-confirm workflow. Everything binds to `127.0.0.1`; the
only permitted outbound call is to a local Ollama instance at
`localhost:11434`. No telemetry, no external APIs.

This is a greenfield build — the entire `backend/`, `frontend/`,
`docker-compose.yml`, `Makefile`, `README.md`, and `.env.example` are new.

## What Was Built

### Backend (`backend/app`, Python 3.11+, FastAPI, SQLite, ChromaDB)

| Module | Responsibility |
|---|---|
| `config.py` | Pydantic-v2 `Settings` singleton; every value sourced from `.env` (see [Configuration](#configuration)); derives `originals_dir`/`outputs_dir`/`chroma_dir`/`db_path` under `DATA_DIR`. |
| `security.py` | `detect_mime()` (magic bytes: `%PDF`, `PK\x03\x04` + DOCX zip-entry check, else UTF-8 text), `sanitize_filename()`, `safe_join()` (path-traversal guard used on every FS op), `new_id()` (uuid4 opaque ids), `enforce_size()`. |
| `db.py` | Raw `sqlite3` with parameterized SQL; tables `documents`, `chats`, `messages` (FK cascade delete), `edit_jobs`. |
| `auth.py` | Single-user password (`secrets.compare_digest`) + `itsdangerous`-signed session cookie; `require_session` FastAPI dependency. |
| `ollama_client.py` | The **only** outbound HTTP client (httpx → `OLLAMA_BASE_URL`): `check_connectivity()`, `embed()`, `generate()`, `generate_stream()`. Fully monkeypatchable so tests never hit a live model. |
| `vectorstore.py` | Thin `chromadb.PersistentClient` wrapper (telemetry disabled); precomputed Ollama embeddings are stored directly (no LlamaIndex, no Chroma-side embedding). |
| `chunking.py` | Pure sliding-window chunker with overlap; Unicode-safe (Arabic + English); tracks `char_start`/`char_end` for citations. |
| `parsers.py` | `parse()`/`extract_full_text()` for PDF (PyMuPDF, read-only), DOCX (`python-docx`, paragraphs+tables), TXT/MD (UTF-8, `errors="replace"`). |
| `ingest.py` | Orchestrates upload → magic-byte validate → size cap → store original verbatim at a **generated** path → parse → chunk → embed → persist to Chroma + SQLite. |
| `rag.py` | `retrieve()` (embed query, Chroma search, cosine `similarity = 1 - distance`, filter by `SIMILARITY_FLOOR`), `answer_stream()` (honest `NOT_FOUND_MESSAGE` with **zero** generation calls when nothing clears the floor; otherwise streams tokens + emits a `citations` event; persists to SQLite). |
| `intent.py` | LLM-driven JSON classifier (`QUESTION` vs `EDIT_REQUEST`); tolerant JSON parsing (code fences, stray text); falls back to `QUESTION` on any parse failure; `resolve_target()` flags ambiguity (no/multiple document matches) so the caller asks instead of guessing. |
| `editor.py` | The edit-and-regenerate engine — see [Edit-and-Regenerate Flow](#edit-and-regenerate-flow) below. |
| `routers/*.py` | `health` (public), `ingest`, `chat`, `documents`, `download` (all behind `require_session`), plus `/auth/login`, `/auth/logout`, `/auth/me` wired in `main.py`. |
| `main.py` | FastAPI app; startup calls `ensure_dirs()` + `init_db()` and logs (never crashes on) Ollama connectivity; CORS restricted to `CORS_ORIGINS`; binds `127.0.0.1:9100` by default. |

### Frontend (`frontend/src`, React + Vite + TypeScript + Tailwind)

`App.tsx` gates on `/auth/me` → `Login.tsx` or the dashboard
(`Sidebar.tsx` + `ChatWindow.tsx`). `Sidebar` composes `UploadPanel.tsx`
(multi-file, per-file progress) and `DocumentList.tsx` (metadata + preview/
delete), with `DocumentPreview.tsx` as a modal. `ChatWindow.tsx` uses the
`useStreamingChat.ts` hook (SSE token/citations/edit-plan events) to drive
`MessageBubble.tsx` (markdown + `rehype-highlight` code blocks, RTL-aware),
`CitationsPanel.tsx`, and `DiffConfirm.tsx` (renders the unified diff, confirm
→ download link → optional re-ingest, cancel discards the pending job).

### Delivery artifacts

`docker-compose.yml` (backend + frontend, all ports published to `127.0.0.1`,
backend reaches host Ollama via `host.docker.internal:11434`), `Makefile`
(`setup`, `dev`, `test`, `lint`, `seed`, `compose-up`), `backend/scripts/seed.py`
(`--mock-embeddings` flag for offline seeding), and the three-part test suite
under `backend/tests/` — all Ollama calls mocked via `conftest.py` fixtures.

## Technical Implementation

### Ingestion (`ingest.py`)

1. Magic bytes decide the type — **never the extension** (`security.detect_mime`); `.txt`-vs-`.md` is only disambiguated by extension for labelling after the type is already confirmed as text.
2. `enforce_size()` rejects anything over `MAX_UPLOAD_MB`.
3. The original is written **byte-for-byte** to `originals_dir/<generated-doc-id><ext>` via `safe_join` — user-supplied names are sanitized but never used as the storage path.
4. `parsers.parse()` yields `{text, page_or_section}` segments → `chunking.chunk_text()` adds overlap and char ranges → each chunk gets metadata `{doc_id, source_file, page_or_section, char_range}`.
5. Chunk texts are embedded in one batch via `ollama_client.embed()` (model = `EMBED_MODEL`) and stored in Chroma with `vectorstore.add_chunks()`.
6. A `documents` row is inserted with the final `chunk_count`.

### Retrieval & chat (`rag.py`, `routers/chat.py`)

- Cosine **distance** from Chroma is converted to similarity via `1 - distance`; hits below `SIMILARITY_FLOOR` are dropped.
- If **no** hits clear the floor, `answer_stream()` yields the fixed honest message and calls the generation model **zero times** — this is asserted in tests with a mock that raises if invoked.
- Otherwise, `build_messages()` assembles a system prompt (answer only from context, cite `source_file — page_or_section`) + last `CHAT_HISTORY_TURNS` messages + a context block, and `generate_stream()` (model = `GEN_MODEL`) is streamed token-by-token over SSE, followed by a `citations` event and SQLite persistence.
- Every `/chat` call first passes through `intent.classify()`. `confirm_job_id` on the request short-circuits straight to `editor.confirm_edit()`.

### Edit-and-Regenerate Flow

This is the feature's hardest and most important path — it edits the
**preserved original file**, never reconstructs anything from vector chunks.

1. **Intent routing** (`intent.classify`) — an LLM call returns strict JSON
   `{"intent", "target_document", "instruction"}`. Malformed output silently
   falls back to `QUESTION` (never crashes the turn). `resolve_target()` marks
   the request ambiguous when the target document is null, unresolvable, or
   would match more than one document; `routers/chat.py` then returns a
   `type: "clarify"` message listing the available documents **instead of
   guessing**.
2. **Planning** (`editor.plan_edit`) — dispatches by `doc_type`:
   - **DOCX** — `_docx_find_replace()` walks every real paragraph run (and
     table cell paragraph), replacing matched text in-place run by run to
     preserve formatting, with a fallback that collapses split-run matches
     into the first run. `_docx_rewrite_section()` locates a heading whose
     text matches the target section, sends **only that section's body text**
     to `ollama_client.generate()` asking for replacement text only, and
     splices the returned text into the first body paragraph programmatically
     — the LLM is never asked to (and never allowed to) emit the whole
     document.
   - **TXT/MD** — the same find-replace/section-rewrite instructions applied
     directly to the text, using markdown-heading (`#`) boundaries to scope a
     section rewrite.
   - **PDF** — `_edit_pdf()` shells out to `soffice --headless --convert-to
     docx`, reuses `_edit_docx()` on the intermediate file, then
     `--convert-to pdf` to export. If `soffice`/`libreoffice` isn't on `PATH`,
     the job is stored with `status="limited"` and a clear message — it never
     fails silently or crashes.
   - A `difflib.unified_diff` between the extracted before/after text is
     computed and stored on the job; the edited bytes are written to a
     **pending** (non-downloadable) path; the original is untouched.
   - Instruction parsing itself is a light heuristic (`_FIND_REPLACE` /
     `_REWRITE_SECTION` regexes) run over the already-classified
     `instruction` string from the intent step.
3. **Diff + confirm** (`routers/chat.py`, `DiffConfirm.tsx`) — the API returns
   `type: "edit_plan"` with `job_id` + `diff_text` and asks the user to
   confirm; nothing is written to `outputs/` yet.
4. **Confirm** (`editor.confirm_edit`) — atomically renames the pending file
   to `outputs_dir/<job_id><ext>`, marks the job `completed`, and returns an
   `EditJobOut` with `download_url = /download/{job_id}`.
5. **Download** (`routers/download.py`) — re-validates the path through
   `safe_join` before returning a `FileResponse` with a friendly, versioned
   filename (`<original-stem>.edited<ext>`); 404s on a missing/unconfirmed job.
6. **Optional re-ingest** — the UI offers to re-upload the downloaded file as
   a new document version (a normal `/ingest` call; no special-cased code
   path).

### Security (`security.py`, applied throughout)

- `detect_mime()` — PDF (`%PDF`), DOCX (zip magic **and** presence of
  `[Content_Types].xml` + a `word/` entry, so a renamed non-DOCX zip is
  rejected), else must decode cleanly as UTF-8 with no NUL bytes to count as
  text.
- `sanitize_filename()` — strips path components/control chars, replaces
  `<>:"/\|?*`, collapses whitespace, caps length at 180 chars, never returns
  empty.
- `safe_join()` — resolves via `os.path.realpath` and raises `PathTraversal`
  unless the result is the base dir or a strict descendant; used for every
  read/write of originals, outputs, and downloads.
- All document/job/chunk identifiers are opaque `uuid4().hex` values — user
  input never reaches a filesystem path directly.
- Auth: `secrets.compare_digest` password check, `itsdangerous`-signed
  HttpOnly/SameSite=Lax session cookie (7-day max age), `require_session`
  dependency on every non-`/health` router.
- All SQL in `db.py` uses `?` placeholders; all request bodies are validated
  Pydantic v2 models (`models.py`).

## How to Use

```bash
cp .env.example .env
# edit .env: set APP_PASSWORD and SESSION_SECRET
ollama pull qwen3:14b   # GEN_MODEL default
ollama pull bge-m3      # EMBED_MODEL default
make setup
make dev
```

- UI: `http://127.0.0.1:5173`
- API: `http://127.0.0.1:9100` (`GET /health` reports Ollama connectivity + model presence)
- Or: `docker compose up --build` (Ollama still runs on the host)
- Seed demo docs without a live model: `make seed`

See the root `README.md` for the full walkthrough, architecture diagram, and
the "How the edit-and-regenerate flow works" section (kept in sync with the
implementation described above).

## Configuration

All values are read from `.env` (see `.env.example` for the authoritative,
commented list) via `backend/app/config.py`; nothing is hardcoded.

| Variable | Default | Purpose |
|---|---|---|
| `GEN_MODEL` | `qwen3:14b` | Ollama generation model tag |
| `EMBED_MODEL` | `bge-m3` | Ollama embedding model tag (multilingual, Arabic+English) |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | The sole permitted outbound target |
| `BACKEND_HOST` / `BACKEND_PORT` | `127.0.0.1` / `9100` | Loopback-only bind |
| `DATA_DIR` | `./data` | Root for `originals/`, `outputs/`, `chroma/`, `app.db` |
| `MAX_UPLOAD_MB` | `50` | Upload size cap |
| `TOP_K` / `SIMILARITY_FLOOR` | `6` / `0.35` | Retrieval breadth and cosine-similarity cutoff |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `1000` / `150` | Chunking (characters) |
| `CHAT_HISTORY_TURNS` | `8` | Messages of history sent for follow-up resolution |
| `APP_PASSWORD` / `SESSION_SECRET` | `change-me` / placeholder | **Must be changed** before real use |
| `CORS_ORIGINS` | `http://127.0.0.1:5173` | Comma-separated allow-list |
| `VITE_API_BASE` | `http://127.0.0.1:9100` | Frontend build/dev-time API base |

## Testing Notes

All backend tests mock Ollama end-to-end (`backend/tests/conftest.py`
monkeypatches `embed`/`generate`/`generate_stream`/`check_connectivity`) — no
live model or network access is required or attempted in CI.

- `backend/tests/test_ingestion.py` — magic-byte rejection, size-cap
  enforcement, byte-identical original preservation, `chunk_count ==
  vectorstore.count_by_doc`.
- `backend/tests/test_retrieval_citation.py` — grounded citation content on a
  matching query; asserts **zero** generation calls on the honest not-found
  path (mock raises if `generate_stream` is invoked).
- `backend/tests/test_docx_edit.py` — full `/chat` → diff → confirm →
  `/download/{job_id}` flow; asserts the original is byte-unchanged after
  planning and the downloaded DOCX is valid, contains the edit, and preserves
  structure.

Recorded results (2026-08-20, see the spec's "Validation Results" section):
`ruff check`, `pytest` (6 passed), backend import smoke test, `scripts.seed
--mock-embeddings`, frontend `npm install`/`type-check`/`lint`/`build`, and
`docker compose config` all pass. The browser end-to-end script
(`.claude/commands/e2e/test_edit_and_regenerate.md`) requires a live Ollama
with both models pulled and must be run manually — it is not part of the
mocked test suite.

## Areas Needing Further Clarification

- **PDF edit fidelity** — the convert→edit→export round trip via LibreOffice
  is inherently lossy for complex layouts; this is called out in the UI and
  README but there's no automated test asserting visual fidelity (only that a
  valid PDF is produced when `soffice` is present).
- **Instruction parsing heuristics** — `editor._parse_find_replace` /
  `_parse_rewrite_section` are regex-based over the LLM-classified
  instruction string; unusual phrasings may not match either pattern and
  would produce a no-op diff. Consider LLM-assisted instruction parsing if
  regex coverage proves insufficient in practice.
- **`.md` vs `.txt` disambiguation** relies on the (sanitized) filename
  extension after content already confirms "is text" — a `.md` file renamed
  `.txt` will be ingested as `txt` type, which only affects the citation
  label and section-boundary heuristics, not correctness of extraction.

## Suggestions for Additional Documentation

- A short "Ollama API compatibility" note (embed vs. embeddings endpoint,
  `/api/chat` streaming shape) if `ollama_client.py`'s tolerant fallbacks ever
  need to be extended for a new Ollama release.
- A CONTRIBUTING-style doc for adding a new document format (parser branch +
  editor branch), since the spec calls out the dispatch-by-`doc_type` pattern
  as the intended extension point.
