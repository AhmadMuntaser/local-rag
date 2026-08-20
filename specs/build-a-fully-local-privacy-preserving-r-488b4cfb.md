# Feature: Local, Privacy-Preserving RAG Dashboard (with Edit-and-Regenerate)

## Metadata
task_id: `47220e9a-a3f5-474c-a255-157c096a6c38`
adw_id: `ea230f17`
project_id: `prj_2be6794d-fdb6-48b5-a992-6dddc03cd51a`
spec_file: `specs/build-a-fully-local-privacy-preserving-r-488b4cfb.md`

## Scope
scope_id: whole_repo
scope_paths: `**/*`
validated_commit: 7ffec0c
expertise_ref: `/workspace/projects/local-rag/trees/sdlc-488b4cfb/.cloudstation/expertise.yaml`

> This repo is **greenfield** per the expertise file (`repo_type: greenfield`, no manifests, no
> application code — only CloudStation bootstrap scaffolding). All commands, scopes, and hot paths
> below are introduced by this spec. Downstream stages must resolve the `whole_repo` scope from the
> expertise file above; do not inline the whole expertise file.

## Feature Description
Build a fully local, privacy-preserving Retrieval-Augmented-Generation (RAG) dashboard that a user
downloads and runs on their own machine against a locally installed Ollama (`http://localhost:11434`).
The application ingests PDF/DOCX/TXT/MD documents, embeds them into a persistent local ChromaDB,
answers questions with grounded citations via a streaming chat UI, manages the document library, and
— the hardest capability — **modifies and regenerates the preserved original documents** (not chunks)
through an LLM-driven intent router, surgical editors, a before→after diff, and a user confirmation
step before producing a downloadable versioned file.

Everything runs on `127.0.0.1` only; the sole permitted outbound call target is the local Ollama at
`localhost:11434`. No telemetry, no external APIs. All model tags are configured via `.env`
(`GEN_MODEL=qwen3:14b`, `EMBED_MODEL=bge-m3`) — never hardcoded. Because the build/CI environment
cannot reach the user's Ollama, **all Ollama calls are mocked or guarded in tests** — no live model
is required to build or test.

## User Story
As a privacy-conscious knowledge worker running everything on my own laptop,
I want to upload my documents, chat with grounded citations, and ask the assistant to edit and
regenerate a document while preserving its formatting,
So that I get trustworthy answers and edited files without any of my data leaving my machine.

## Problem Statement
Cloud RAG tools leak sensitive documents to third parties, hallucinate ungrounded answers, and can
only *talk about* documents — they cannot safely *edit the real file* while preserving its formatting.
There is no self-contained, downloadable dashboard that (a) keeps all data local, (b) refuses to
answer when retrieval finds nothing relevant, and (c) performs surgical, confirmed edits on the
preserved original document and hands back a downloadable versioned file.

## Solution Statement
Deliver a runnable monorepo (`backend/` + `frontend/`) with:
- A **thin, raw RAG pipeline** (direct ChromaDB + Ollama HTTP calls — **no LlamaIndex**) so the edit
  path stays fully separate from the vector store.
- **FastAPI** backend (Python 3.11+, Pydantic v2, uvicorn) exposing `/health`, `/ingest`, `/chat`
  (intent-routed: RAG stream *or* edit job), `/documents` (list/preview/delete), `/download/{job_id}`,
  and auth endpoints; **SQLite** for metadata (`documents`, `chats`, `messages`, `edit_jobs`);
  **filesystem** for preserved originals and regenerated outputs; **ChromaDB** persistent store.
- A **React + Vite + TypeScript + Tailwind** dashboard: streaming chat (markdown + code blocks),
  document sidebar (upload/list/preview/delete/download), per-message citations panel, and an
  edit diff-confirm modal.
- **Security-first** design: bind to `127.0.0.1`, magic-byte type validation, size caps, filename
  sanitization, path-traversal prevention on every FS op, generated IDs (never user paths), safe
  parser modes, parameterized SQL, Pydantic validation, single-user auth, `.env`-only config.
- Delivered with `docker-compose.yml`, `Makefile` (`make dev`), `README.md`, `.env.example`, a seed
  script, and tests (ingestion, retrieval-with-citation, one end-to-end DOCX edit-and-download) with
  Ollama mocked.

## Relevant Files
This is a greenfield repo; there are **no existing source files** to modify. Every file below is new.
The pre-existing repo contents are bootstrap-only: `.cloudstation/expertise.yaml` (scope reference),
`.cloudstation/settings.json`, `.mcp.json`, `.gitignore`, and `agents/*/adw_state.json` (records
`backend_port: 9100`). Read the expertise file's `whole_repo` scope before starting.

Key facts to reuse from the repo:
- **Backend port `9100`** (from `agents/ea230f17/adw_state.json`) — bind uvicorn to `127.0.0.1:9100`.
- `.gitignore` already ignores `.claude/`, `.orbit/`, `agents/`, `logs/`.

### New Files
See the per-file `### TASK-NNN` sections below — every deliverable file has exactly one task.

Config / docs (repo root):
- `.env.example`, `Makefile`, `docker-compose.yml`, `README.md`, `.gitignore` (extended)

Backend (`backend/`):
- `requirements.txt`, `Dockerfile`, `pyproject.toml`
- `app/__init__.py`, `app/config.py`, `app/db.py`, `app/models.py`, `app/security.py`, `app/auth.py`,
  `app/ollama_client.py`, `app/vectorstore.py`, `app/chunking.py`, `app/parsers.py`, `app/ingest.py`,
  `app/rag.py`, `app/intent.py`, `app/editor.py`, `app/main.py`
- `app/routers/__init__.py`, `app/routers/health.py`, `app/routers/ingest.py`, `app/routers/chat.py`,
  `app/routers/documents.py`, `app/routers/download.py`
- `scripts/seed.py`
- `tests/conftest.py`, `tests/test_ingestion.py`, `tests/test_retrieval_citation.py`,
  `tests/test_docx_edit.py`

Frontend (`frontend/`):
- `package.json`, `vite.config.ts`, `tsconfig.json`, `tailwind.config.js`, `postcss.config.js`,
  `index.html`, `.eslintrc.cjs`, `Dockerfile`
- `src/main.tsx`, `src/index.css`, `src/types.ts`, `src/api/client.ts`, `src/hooks/useStreamingChat.ts`,
  `src/App.tsx`
- `src/components/Login.tsx`, `src/components/Sidebar.tsx`, `src/components/UploadPanel.tsx`,
  `src/components/DocumentList.tsx`, `src/components/DocumentPreview.tsx`, `src/components/ChatWindow.tsx`,
  `src/components/MessageBubble.tsx`, `src/components/CitationsPanel.tsx`, `src/components/DiffConfirm.tsx`

E2E:
- `.claude/commands/e2e/test_edit_and_regenerate.md`

> The instructions reference `.claude/commands/test_e2e.md` and
> `.claude/commands/e2e/test_basic_query.md` as examples for authoring an E2E test file. These do not
> exist in this greenfield repo; if present at build time, read them for format, otherwise make the
> new E2E file self-contained per the template embedded in TASK-057.

## Implementation Plan
### Phase 1: Foundation (M1)
Establish config-by-`.env` (Pydantic settings), SQLite schema and connection helper, security
primitives (magic-byte detection, filename sanitization, path-traversal guards), the Ollama HTTP
client with a fail-fast connectivity/model check, the ChromaDB wrapper, Pydantic request/response
models, auth, and the FastAPI skeleton with `/health`. Everything binds to `127.0.0.1`.

### Phase 2: Core Implementation (M2–M3, M6)
Build the ingestion pipeline (parse → chunk-with-overlap → embed → persist to Chroma + SQLite, saving
the untouched original), the RAG retrieval/answer/streaming module with a similarity floor and honest
"not found" behavior, the intent classifier, and the edit engine (DOCX surgical edits, TXT/MD
transforms, PDF via convert→edit→export, diff generation, confirm→regenerate→download).

### Phase 3: Integration (M4–M5, M7)
Wire routers (`/ingest`, `/chat` intent-routed streaming, `/documents` list/preview/delete-cascade,
`/download/{job_id}`, auth) into `main.py`; build the React dashboard (login gate, upload with
progress, document sidebar, streaming chat with markdown + citations, diff-confirm modal); add the
seed script; harden security; author tests (mocked Ollama) and the README; provide docker-compose and
`make dev`.

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom. Each `### TASK-NNN` produces exactly one file.
Respect `Depends On`. Tasks marked `Parallel: true` may run concurrently with their sibling tasks once
their dependencies are met.

---

### TASK-001: Backend Python dependency manifest
Depends On: none
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `backend/requirements.txt`
- Purpose: Pin the backend's Python dependencies (package manager: **pip**, not uv/cargo).
- Requirements:
  - Include: `fastapi`, `uvicorn[standard]`, `pydantic>=2`, `pydantic-settings`, `python-multipart`
    (uploads), `httpx` (Ollama HTTP), `chromadb`, `pymupdf` (PyMuPDF/`fitz`), `python-docx`,
    `passlib[bcrypt]` (password hashing), `itsdangerous` (session signing), `sse-starlette` (SSE),
    `pytest`, `ruff`.
  - Pin to reasonable current major versions with `>=` lower bounds; do not pin exact patch.
  - Add a comment noting `libreoffice`/`soffice` is a **system** dependency (not pip) required for PDF
    export, and that it is optional/guarded.
- Acceptance Criteria: `pip install -r backend/requirements.txt` resolves; file lists every import used
  across `backend/app/**` and `backend/tests/**`.

---

### TASK-002: Environment variable template
Depends On: none
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `.env.example`
- Purpose: Document every configurable value with safe defaults; source of truth for `config.py`.
- Requirements:
  - Include, with defaults and inline comments:
    - `GEN_MODEL=qwen3:14b`
    - `EMBED_MODEL=bge-m3`
    - `OLLAMA_BASE_URL=http://localhost:11434`
    - `BACKEND_HOST=127.0.0.1`, `BACKEND_PORT=9100`
    - `DATA_DIR=./data` (root for `originals/`, `outputs/`, `chroma/`, `app.db`)
    - `MAX_UPLOAD_MB=50`
    - `TOP_K=6`, `SIMILARITY_FLOOR=0.35` (cosine distance-based; document meaning), `CHUNK_SIZE=1000`,
      `CHUNK_OVERLAP=150`, `CHAT_HISTORY_TURNS=8`
    - `APP_PASSWORD=change-me` (single-user auth), `SESSION_SECRET=please-generate-a-random-secret`
    - `CORS_ORIGINS=http://127.0.0.1:5173`
    - Frontend: `VITE_API_BASE=http://127.0.0.1:9100`
  - No real secrets; note the user must copy to `.env` and change `APP_PASSWORD`/`SESSION_SECRET`.
- Acceptance Criteria: Every env var read in `backend/app/config.py` and `frontend/**` appears here with
  a documented default.

---

### TASK-003: Backend build/lint/test config
Depends On: none
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `backend/pyproject.toml`
- Purpose: Configure ruff (lint) and pytest for the backend.
- Requirements:
  - `[tool.ruff]`: target py311, sensible line-length (100), enable common rule sets.
  - `[tool.pytest.ini_options]`: `testpaths = ["tests"]`, quiet default, `pythonpath = ["."]` so
    `import app...` works from `backend/`.
  - Do NOT use build backends/packaging beyond tooling config (app runs from source).
- Acceptance Criteria: `cd backend && ruff check app tests` and `pytest` discover files using this config.

---

### TASK-004: Backend package marker
Depends On: none
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `backend/app/__init__.py`
- Purpose: Mark `app` as a package.
- Requirements: Empty or a one-line docstring/`__version__`.
- Acceptance Criteria: `import app` succeeds from `backend/`.

---

### TASK-005: Configuration settings module
Depends On: TASK-001, TASK-002
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `backend/app/config.py`
- Purpose: Central Pydantic-v2 `Settings` loaded from `.env`; no decorators; single `get_settings()`.
- Requirements:
  - Use `pydantic_settings.BaseSettings` with fields mirroring `.env.example` (typed: str/int/float).
  - Provide a plain module-level `settings = Settings()` plus a `get_settings()` function returning it
    (no `@lru_cache` decorator — keep it simple: a module-level singleton).
  - Derive absolute paths: `originals_dir`, `outputs_dir`, `chroma_dir`, `db_path` under `DATA_DIR`;
    provide an `ensure_dirs()` helper that `mkdir(parents=True, exist_ok=True)` for each.
  - `cors_origins` parsed from comma-separated string to list.
  - Never hardcode model tags — always read from env with the documented defaults as fallbacks.
- Acceptance Criteria: Importing settings without a `.env` yields documented defaults; `ensure_dirs()`
  creates the data subdirectories idempotently.

---

### TASK-006: Security primitives module
Depends On: TASK-005
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `backend/app/security.py`
- Purpose: Reusable security helpers used by ingestion, editor, and download.
- Requirements:
  - `detect_mime(head_bytes: bytes) -> str | None`: identify PDF (`%PDF`), DOCX/ZIP (`PK\x03\x04`
    + verify `[Content_Types].xml`/`word/` entry for DOCX), and treat TXT/MD as UTF-8-decodable text;
    do NOT trust the file extension. Return a canonical type string (`pdf`/`docx`/`txt`/`md`) or None.
  - `ALLOWED_TYPES` mapping and `is_allowed(mime) -> bool`.
  - `sanitize_filename(name: str) -> str`: strip directory components, control chars, and reduce to a
    safe basename; collapse spaces; cap length.
  - `safe_join(base_dir: str, *parts) -> str`: resolve and assert the result stays within `base_dir`
    (raise on traversal); use `os.path.realpath` comparison. Used on EVERY filesystem op.
  - `new_id() -> str`: generated opaque id (uuid4 hex) for doc/job/file ids — never user paths.
  - `enforce_size(nbytes, max_mb)`: raise a typed error when exceeding cap.
  - Define lightweight exception classes (`UnsupportedFileType`, `FileTooLarge`, `PathTraversal`).
- Acceptance Criteria: Traversal attempts (`../`, absolute paths, symlink escapes) raise; DOCX detected
  by magic bytes even when renamed `.txt`; unit-testable pure functions (no I/O side effects except
  realpath).

---

### TASK-007: SQLite database layer and schema
Depends On: TASK-005
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `backend/app/db.py`
- Purpose: SQLite connection helper + schema init; **parameterized SQL only**.
- Requirements:
  - `get_conn()` returning a `sqlite3.Connection` with `row_factory = sqlite3.Row`,
    `PRAGMA foreign_keys = ON`, and a connection-per-request pattern (or thread-safe helper).
  - `init_db()` creating tables (idempotent, `CREATE TABLE IF NOT EXISTS`):
    - `documents(id TEXT PK, filename TEXT, doc_type TEXT, size_bytes INT, chunk_count INT,
      stored_path TEXT, created_at TEXT)`
    - `chats(id TEXT PK, title TEXT, created_at TEXT)`
    - `messages(id TEXT PK, chat_id TEXT FK->chats.id ON DELETE CASCADE, role TEXT, content TEXT,
      citations_json TEXT, created_at TEXT)`
    - `edit_jobs(id TEXT PK, doc_id TEXT FK->documents.id, status TEXT, instruction TEXT,
      diff_text TEXT, output_path TEXT, created_at TEXT, confirmed_at TEXT)`
  - Provide thin CRUD helpers (all parameterized): insert/get/list/delete for documents; create chat;
    add message; list recent messages by chat (limited by `CHAT_HISTORY_TURNS`); create/get/update
    edit_job. No ORM; plain functions; no decorators.
  - Note: deleting a document must be coordinated with vector + file deletion by the caller
    (documents-router) — provide `delete_document(id)` that returns the row (incl. `stored_path`) so
    the caller can cascade.
- Acceptance Criteria: `init_db()` is idempotent; all queries use `?` placeholders; FK cascade works
  for messages; helpers return `sqlite3.Row`/dicts.

---

### TASK-008: Pydantic request/response models
Depends On: TASK-005
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `backend/app/models.py`
- Purpose: Pydantic v2 schemas validating all inputs/outputs.
- Requirements:
  - `LoginRequest{password}`, `LoginResponse{ok}`.
  - `DocumentOut{id, filename, doc_type, size_bytes, chunk_count, created_at}`.
  - `PreviewOut{id, filename, text, truncated}`.
  - `Citation{doc_id, source_file, page_or_section, char_range, score}`.
  - `ChatRequest{chat_id?: str|None, message: str, target_document?: str|None, confirm_job_id?: str|None}`.
  - `IntentResult{intent: Literal["QUESTION","EDIT_REQUEST"], target_document: str|None, instruction: str}`.
  - `EditJobOut{job_id, doc_id, status, diff_text, download_url|None}`.
  - `HealthOut{status, ollama_reachable, gen_model, embed_model, models_present: dict}`.
  - Strict validation (e.g., non-empty message, bounded lengths). No decorators beyond Pydantic model
    definitions.
- Acceptance Criteria: Invalid payloads (empty message, wrong intent literal) raise validation errors;
  models importable without side effects.

---

### TASK-009: Ollama HTTP client with fail-fast model check
Depends On: TASK-005
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `backend/app/ollama_client.py`
- Purpose: All Ollama interaction via direct HTTP (httpx) to `OLLAMA_BASE_URL` — the ONLY outbound
  target. Fully mockable in tests.
- Requirements:
  - `check_connectivity() -> dict`: GET `/api/tags`; return `{reachable: bool, models: [names],
    gen_present: bool, embed_present: bool}`; never raise on connection error — return `reachable=False`.
  - `embed(texts: list[str]) -> list[list[float]]`: POST `/api/embed` (or `/api/embeddings` per Ollama
    API) with `EMBED_MODEL`; batch-capable.
  - `generate_stream(prompt|messages, options) -> Iterator[str]`: POST `/api/chat` with `stream=true`
    using `GEN_MODEL`; yield token deltas.
  - `generate(prompt|messages) -> str`: non-streaming completion (used by intent classifier + edit
    rewrite), `stream=false`.
  - All functions read model tags from settings (never hardcode). Timeouts set; connect only to
    localhost. Provide a module-level indirection so tests can monkeypatch (`_client` / functions).
  - Add a `require_models()` that raises a typed error listing any missing model (for fail-fast at
    startup or before an operation).
- Acceptance Criteria: With Ollama unreachable, `check_connectivity()` returns `reachable=False` (no
  crash); functions are monkeypatchable in tests without any live server; no non-localhost hosts used.

---

### TASK-010: ChromaDB persistent vector store wrapper
Depends On: TASK-005
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `backend/app/vectorstore.py`
- Purpose: Thin wrapper over persistent ChromaDB — no LlamaIndex.
- Requirements:
  - `get_collection()` using `chromadb.PersistentClient(path=settings.chroma_dir)` with a fixed
    collection name (e.g., `documents`); disable Chroma telemetry/anonymized usage (`anonymized_telemetry=False`).
  - `add_chunks(doc_id, ids, embeddings, documents, metadatas)`: store chunk text + per-chunk metadata
    `{source_file, page_or_section, char_range, doc_id}` with precomputed embeddings (we embed via
    Ollama, not Chroma's embedder).
  - `query(embedding, top_k, where?) -> list[hits]`: return documents, metadatas, and distances.
  - `delete_by_doc(doc_id)`: delete all vectors where `doc_id == id` (cascade support).
  - `count_by_doc(doc_id) -> int`.
  - Distances are cosine; document how a `SIMILARITY_FLOOR` maps to distance for the RAG filter.
- Acceptance Criteria: Persistent dir created under `DATA_DIR/chroma`; add/query/delete round-trip works
  with injected fake embeddings; deleting by `doc_id` removes exactly that doc's vectors.

---

### TASK-011: Text chunking with overlap
Depends On: TASK-005
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `backend/app/chunking.py`
- Purpose: Deterministic chunker producing chunk text + char ranges for citation metadata.
- Requirements:
  - `chunk_text(text: str, chunk_size: int, overlap: int) -> list[Chunk]` where `Chunk` carries
    `{text, char_start, char_end}` — sliding window over characters (or token-approx) with overlap.
  - Preserve enough to compute `char_range`; handle short docs (single chunk) and empty text (no chunks).
  - Unicode-safe (Arabic + English); do not split surrogate pairs.
  - Pure function, no I/O.
- Acceptance Criteria: For a known string, chunk boundaries and overlaps are exact and reconstruct
  coverage; empty input → `[]`; Arabic text chunks without corruption.

---

### TASK-012: Document parsers (PDF/DOCX/TXT/MD) in safe modes
Depends On: TASK-006
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `backend/app/parsers.py`
- Purpose: Extract text + structural units (page/section) from untrusted files, safely.
- Requirements:
  - `parse(stored_path, doc_type) -> list[Segment]` where `Segment = {text, page_or_section}`:
    - PDF (PyMuPDF/`fitz`): iterate pages; `page_or_section = "page N"`. Do not execute embedded JS;
      open read-only; treat as untrusted.
    - DOCX (`python-docx`): iterate paragraphs + tables; `page_or_section = "section: <nearest heading>"`
      or paragraph index; do NOT execute macros/embedded objects (python-docx does not, but document
      this and avoid loading external relationships).
    - TXT/MD: read as UTF-8 (errors=replace); one segment or split on headings for MD.
  - `extract_full_text(stored_path, doc_type) -> str` for preview.
  - All file access goes through `security.safe_join`/validated absolute paths only.
  - No network calls; parsers must not resolve external references.
- Acceptance Criteria: Given sample fixtures, returns non-empty segments with correct page/section
  labels; malformed files raise a handled error rather than crashing; Arabic text preserved.

---

### TASK-013: Single-user auth (session-based)
Depends On: TASK-005, TASK-008
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `backend/app/auth.py`
- Purpose: Simple single-user password + signed session cookie so the app isn't open on the LAN.
- Requirements:
  - Verify submitted password against `APP_PASSWORD` (constant-time compare; optionally bcrypt-hash if
    an `APP_PASSWORD_HASH` is provided — keep simple: plaintext compare via `secrets.compare_digest`).
  - Issue a signed session token using `itsdangerous` with `SESSION_SECRET`; set as HttpOnly,
    SameSite=Lax cookie (Secure omitted since localhost/http).
  - `require_session` dependency (a plain FastAPI dependency function, no custom decorator) that
    validates the cookie and returns/raises 401.
  - `login(password)` and `logout()` helpers producing/clearing the cookie.
- Acceptance Criteria: Wrong password → 401; valid login sets a signed cookie; protected dependency
  rejects missing/invalid/expired tokens; secret read from env only.

---

### TASK-014: Ingestion pipeline
Depends On: TASK-006, TASK-007, TASK-009, TASK-010, TASK-011, TASK-012
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `backend/app/ingest.py`
- Purpose: Orchestrate upload → validate → store original (unchanged) → parse → chunk → embed → persist.
- Requirements:
  - `ingest_upload(filename, raw_bytes) -> DocumentOut`:
    1. Read magic bytes; `detect_mime`; reject unsupported (`UnsupportedFileType`).
    2. `enforce_size(len(raw_bytes), MAX_UPLOAD_MB)`.
    3. `doc_id = new_id()`; `safe_name = sanitize_filename(filename)`; store under
       `originals_dir` at a **generated** path `safe_join(originals_dir, doc_id + ext)` — **never** a
       user-provided path. Write bytes verbatim; the original MUST remain byte-identical (needed for
       edit capability).
    4. `parse` → segments; `chunk_text` per segment; build per-chunk metadata
       `{source_file: safe_name, page_or_section, char_range, doc_id}`.
    5. `embed` chunk texts via Ollama; `vectorstore.add_chunks`.
    6. Insert `documents` row with `chunk_count`, `stored_path`, `size_bytes`, `doc_type`, `created_at`.
    7. Return `DocumentOut`.
  - Provide a status/progress hook (callback or yielded events) so the router can stream ingestion
    progress to the UI.
  - Guard Ollama embedding behind the client indirection so tests mock it.
- Acceptance Criteria: A DOCX/TXT ingests end-to-end with mocked embeddings; original file on disk is
  byte-identical to input; `documents.chunk_count == vectorstore.count_by_doc(doc_id)`; oversized/
  unsupported inputs raise typed errors.

---

### TASK-015: RAG retrieval, prompting, and streaming
Depends On: TASK-007, TASK-009, TASK-010, TASK-008
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `backend/app/rag.py`
- Purpose: Retrieve top-k with similarity floor, build a grounded prompt, stream the answer, emit
  citations, and refuse to hallucinate.
- Requirements:
  - `retrieve(query, top_k, floor) -> list[Citation+text]`: embed query via Ollama; `vectorstore.query`;
    filter by similarity floor (convert distance→similarity); return hits with metadata.
  - `build_messages(query, hits, history)`: system prompt that instructs the model to answer ONLY from
    provided context and to cite `source_file` + `page_or_section`; include recent chat history
    (`CHAT_HISTORY_TURNS`) to resolve follow-ups.
  - `answer_stream(chat_id, query, history) -> Iterator[event]`: if no hits pass the floor, yield a
    single event whose text is exactly the honest **"not found in your documents"** message (NO model
    call, NO hallucination); otherwise stream tokens from `ollama_client.generate_stream` and finally
    emit a `citations` event with the `Citation` list. Persist the final assistant message + citations
    JSON to SQLite.
  - Keep citations grounded in the actually-retrieved hits.
- Acceptance Criteria: Empty/low-similarity retrieval yields the honest not-found message and makes no
  generation call (verifiable with a mock that would fail if called); a populated retrieval streams
  tokens and returns citations naming the correct file + page/section.

---

### TASK-016: Intent classifier (QUESTION vs EDIT_REQUEST)
Depends On: TASK-009, TASK-008, TASK-007
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `backend/app/intent.py`
- Purpose: Classify each chat turn via the LLM with a strict JSON classifier prompt.
- Requirements:
  - `classify(message, documents: list[DocumentOut], history) -> IntentResult`:
    - Build a strict prompt instructing the model to return ONLY JSON:
      `{"intent":"QUESTION|EDIT_REQUEST","target_document":"<doc_id or null>","instruction":"..."}`.
    - Provide the available documents (id + filename) so the model can resolve `target_document`.
    - Call `ollama_client.generate` (non-streaming); robustly parse JSON (extract first JSON object,
      tolerate code fences); validate into `IntentResult`; default to `QUESTION` on parse failure.
  - `resolve_target(intent_result, documents) -> tuple[doc_id|None, ambiguous: bool]`: if EDIT_REQUEST
    and `target_document` is null/unresolvable/matches multiple, mark `ambiguous=True` so the chat
    router ASKS the user rather than guessing.
- Acceptance Criteria: With a mocked LLM returning valid JSON, produces the correct `IntentResult`;
  ambiguous/absent target flags `ambiguous=True`; malformed model output falls back to QUESTION.

---

### TASK-017: Edit-and-regenerate engine
Depends On: TASK-006, TASK-007, TASK-009, TASK-012
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `backend/app/editor.py`
- Purpose: Surgically edit the PRESERVED ORIGINAL (never reconstruct from chunks), produce a diff, and
  on confirm write a versioned regenerated file to the outputs dir.
- Requirements:
  - `plan_edit(doc_row, instruction) -> EditJob`:
    - DOCX (`python-docx`): open the stored original; iterate real paragraphs/runs/tables; apply the
      instruction surgically — find-replace (e.g., "2025"→"2026") across runs preserving run
      formatting; for a section rewrite, locate the target heading/section, send ONLY that section's
      text + instruction to `ollama_client.generate` asking for **REPLACEMENT TEXT ONLY**, and insert
      it programmatically (do NOT let the LLM emit the whole file). Preserve styles/headings/tables.
    - TXT/MD: load full text; apply direct transforms (find-replace / section rewrite via LLM
      replacement-only).
    - PDF: convert to DOCX or structured extraction, edit as DOCX, then export back to PDF via
      LibreOffice headless (`soffice --headless --convert-to pdf`); if `soffice` is unavailable, mark
      the job with a clear limitation message. Surface this PDF limitation to the UI.
  - Compute a human-readable before→after **diff summary** (`difflib.unified_diff` on extracted text)
    stored in `edit_jobs.diff_text`; set job `status="pending_confirm"`; do NOT overwrite the original.
  - `confirm_edit(job_id) -> EditJobOut`: write the regenerated file to `outputs_dir` at a generated
    versioned path (`safe_join(outputs_dir, job_id + ext)`); set `status="completed"`,
    `output_path`, `confirmed_at`; original remains intact.
  - `output_path_for(job_id)` used by the download route (validated via `safe_join`).
  - All LLM calls guarded/mockable; all FS ops via `safe_join`.
- Acceptance Criteria: A "change every 2025 to 2026 and rewrite the introduction" instruction on a
  DOCX yields a non-empty diff, keeps the original byte-identical, and on confirm writes a valid
  openable DOCX with preserved formatting to `outputs/`; PDF path degrades gracefully when `soffice`
  is missing.

---

### TASK-018: Routers package marker
Depends On: TASK-004
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `backend/app/routers/__init__.py`
- Purpose: Mark `app.routers` as a package.
- Requirements: Empty or a one-line docstring.
- Acceptance Criteria: `from app.routers import ...` works.

---

### TASK-019: Health router
Depends On: TASK-009, TASK-008, TASK-013
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `backend/app/routers/health.py`
- Purpose: `/health` endpoint reporting Ollama connectivity and model presence (fail-fast diagnostics).
- Requirements:
  - `GET /health` (no auth required) returning `HealthOut` from `ollama_client.check_connectivity()`
    plus configured `gen_model`/`embed_model`.
  - Never raise if Ollama is down — report `ollama_reachable=false`.
- Acceptance Criteria: Returns 200 with the reachable flag both when Ollama is up (mock true) and down
  (mock false).

---

### TASK-020: Ingest router (with progress)
Depends On: TASK-014, TASK-013, TASK-008
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `backend/app/routers/ingest.py`
- Purpose: `/ingest` multi-file upload endpoint (auth-protected) with progress/status.
- Requirements:
  - `POST /ingest` accepting one or more `UploadFile`s (`python-multipart`); for each: call
    `ingest.ingest_upload`; enforce size/type via the pipeline; return a list of `DocumentOut` (or an
    SSE/stream of progress events per file — document which; simplest acceptable: return results array
    plus per-file status).
  - Guard with `require_session`.
  - Handle partial failures (one bad file doesn't abort the batch); return per-file success/error.
- Acceptance Criteria: Uploading a valid DOCX returns its `DocumentOut`; an oversized/unsupported file
  returns a per-file error without crashing the batch; unauthenticated request → 401.

---

### TASK-021: Chat router (intent-routed streaming + edit jobs)
Depends On: TASK-015, TASK-016, TASK-017, TASK-013, TASK-008, TASK-007
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `backend/app/routers/chat.py`
- Purpose: `/chat` — the intent-routed entrypoint (auth-protected).
- Requirements:
  - `POST /chat` accepting `ChatRequest`:
    1. If `confirm_job_id` present → call `editor.confirm_edit` and return `EditJobOut` (with
       `download_url = /download/{job_id}`), and offer re-ingest of the regenerated file (capability 6.5).
    2. Else classify via `intent.classify` using the current document list + history.
    3. QUESTION → stream RAG answer via SSE (`sse-starlette` `EventSourceResponse`) from
       `rag.answer_stream`, emitting token events then a citations event.
    4. EDIT_REQUEST → resolve target; if ambiguous, return a message asking the user WHICH document
       (do not guess); otherwise `editor.plan_edit`, persist the job, and return the before→after diff
       + `job_id` with a request for confirmation (no file written yet).
  - Create/lookup `chat_id`; persist user + assistant messages; include `CHAT_HISTORY_TURNS` of history.
  - SSE responses must set headers to disable buffering; bind localhost only.
- Acceptance Criteria: A question streams tokens + citations; an edit request returns a diff + job id
  awaiting confirmation; a confirm request returns a download URL; ambiguous edit target asks the user;
  unauthenticated → 401.

---

### TASK-022: Documents router (list/preview/delete-cascade)
Depends On: TASK-007, TASK-010, TASK-006, TASK-013, TASK-008
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `backend/app/routers/documents.py`
- Purpose: `/documents` management endpoints (auth-protected).
- Requirements:
  - `GET /documents` → list `DocumentOut` (name, type, size, chunk_count, created_at).
  - `GET /documents/{doc_id}/preview` → `PreviewOut` via `parsers.extract_full_text` (truncated with a
    flag; path validated by `safe_join`).
  - `DELETE /documents/{doc_id}` → cascade: `vectorstore.delete_by_doc`, delete the stored original
    file (via `safe_join`, guarded), and `db.delete_document`. Return 204/ok. All-or-nothing best
    effort with clear error if any step fails.
  - Guard with `require_session`.
- Acceptance Criteria: Delete removes the SQLite row, the Chroma vectors, AND the on-disk original;
  preview returns extracted text; list reflects current state; unauthenticated → 401.

---

### TASK-023: Download router
Depends On: TASK-017, TASK-006, TASK-013, TASK-007
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `backend/app/routers/download.py`
- Purpose: `/download/{job_id}` to fetch the regenerated file (auth-protected).
- Requirements:
  - `GET /download/{job_id}`: look up `edit_jobs`; ensure `status="completed"`; resolve
    `output_path` via `safe_join(outputs_dir, ...)`; return `FileResponse` with a safe download
    filename (versioned, derived from the original name) and correct content-type.
  - 404 if job missing/not completed; path-traversal-safe.
- Acceptance Criteria: Completed job downloads the regenerated file with a sensible filename; missing/
  unconfirmed job → 404; no path traversal possible; unauthenticated → 401.

---

### TASK-024: FastAPI application entrypoint
Depends On: TASK-019, TASK-020, TASK-021, TASK-022, TASK-023, TASK-013, TASK-005, TASK-007
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `backend/app/main.py`
- Purpose: Wire everything into the FastAPI app; bind to `127.0.0.1`; startup init.
- Requirements:
  - Create `app = FastAPI(...)`; on startup: `settings.ensure_dirs()`, `db.init_db()`, and log Ollama
    connectivity (warn, do not crash, if models missing).
  - CORS restricted to `settings.cors_origins` (default `http://127.0.0.1:5173`).
  - Include routers: health, ingest, chat, documents, download; add `POST /auth/login`,
    `POST /auth/logout`, `GET /auth/me` using `auth`.
  - `if __name__ == "__main__": uvicorn.run(app, host=settings.backend_host, port=settings.backend_port)`
    — host MUST default to `127.0.0.1`, port `9100`.
  - No decorators beyond FastAPI route/router registration.
- Acceptance Criteria: App imports and starts; `/health` reachable; server binds `127.0.0.1:9100`;
  protected routes require a session.

---

### TASK-025: Seed script
Depends On: TASK-014, TASK-005
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `backend/scripts/seed.py`
- Purpose: Populate the app with a couple of sample documents for a quick demo.
- Requirements:
  - Create small sample TXT/MD (and optionally a generated DOCX) in-memory or from bundled fixtures and
    run them through `ingest.ingest_upload`.
  - Guard/mocking note: if Ollama is unreachable, print a clear message and skip embedding-dependent
    steps rather than crashing (so seeding is safe without a live model). Provide a `--mock-embeddings`
    flag that injects deterministic fake embeddings.
  - Runnable as `python -m scripts.seed` from `backend/`.
- Acceptance Criteria: Running with `--mock-embeddings` creates seeded `documents` rows and originals on
  disk without a live Ollama.

---

### TASK-026: Pytest fixtures / conftest (with Ollama mocking)
Depends On: TASK-005, TASK-007, TASK-009, TASK-010
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `backend/tests/conftest.py`
- Purpose: Shared fixtures: temp `DATA_DIR`, initialized DB, mocked Ollama, sample files.
- Requirements:
  - Fixture that points `settings.data_dir` at a `tmp_path`, calls `ensure_dirs()` + `init_db()`.
  - `mock_ollama` fixture that monkeypatches `ollama_client.embed` (deterministic vectors),
    `generate`, `generate_stream`, and `check_connectivity` so **no live model** is needed.
  - Helpers to build a minimal in-memory DOCX (via python-docx) and a TXT sample containing "2025" and
    an "Introduction" heading for the edit test.
  - A FastAPI `TestClient` fixture with an authenticated session cookie.
- Acceptance Criteria: Tests using these fixtures run with no network and no live Ollama; DOCX helper
  produces a valid file.

---

### TASK-027: Ingestion test
Depends On: TASK-014, TASK-026
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `backend/tests/test_ingestion.py`
- Purpose: Verify the ingestion pipeline and original-preservation invariant.
- Requirements:
  - Ingest a TXT and a DOCX (mocked embeddings); assert `documents` row created, `chunk_count > 0`,
    `chunk_count == vectorstore.count_by_doc`, and stored original bytes equal the input bytes.
  - Assert magic-byte rejection of a bogus/renamed unsupported file and size-cap enforcement.
- Acceptance Criteria: All assertions pass under `pytest` with no live Ollama.

---

### TASK-028: Retrieval-with-citation test
Depends On: TASK-015, TASK-026
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `backend/tests/test_retrieval_citation.py`
- Purpose: Verify grounded citations and the honest not-found path.
- Requirements:
  - Ingest a doc, then query with a matching question; assert the streamed answer includes citations
    naming the correct `source_file` + `page_or_section`.
  - Assert that when retrieval returns nothing above the similarity floor, the response is exactly the
    honest "not found in your documents" message and `generate_stream` is NOT called (mock raises if
    called).
- Acceptance Criteria: Both assertions pass; no live model used.

---

### TASK-029: End-to-end DOCX edit-and-download test
Depends On: TASK-017, TASK-021, TASK-023, TASK-026
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `backend/tests/test_docx_edit.py`
- Purpose: The critical §6 flow, end-to-end with mocked Ollama.
- Requirements:
  - Ingest a DOCX containing "2025" and an "Introduction" section.
  - Mock intent classification to return `EDIT_REQUEST` targeting that doc with instruction
    "change every 2025 to 2026 and rewrite the introduction"; mock the rewrite LLM call to return
    replacement text.
  - Call `/chat` → assert a non-empty before→after diff + `job_id`, and the original on disk is
    unchanged. Then call `/chat` with `confirm_job_id` → assert an `EditJobOut` with a download URL.
    Then `GET /download/{job_id}` → assert a valid DOCX is returned, "2025" no longer present /
    replaced with "2026", and formatting/structure preserved (openable by python-docx).
- Acceptance Criteria: Full flow passes offline; original preserved; regenerated DOCX valid and edited.

---

### TASK-030: Backend Dockerfile
Depends On: TASK-001
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `backend/Dockerfile`
- Purpose: Container image for the backend, including LibreOffice for PDF export.
- Requirements:
  - Base on `python:3.11-slim`; install system deps incl. `libreoffice`/`soffice` (headless) for PDF
    export (comment that it is large/optional).
  - Copy `requirements.txt`, `pip install`, copy app; expose the backend port; default command runs
    uvicorn bound to `0.0.0.0` **inside the container only** (compose maps to host `127.0.0.1`).
  - Set env passthrough for the `.env` values.
- Acceptance Criteria: `docker build backend/` succeeds structurally; image runs uvicorn.

---

### TASK-031: Frontend package manifest
Depends On: none
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `frontend/package.json`
- Purpose: Frontend deps + scripts (package manager: **npm**).
- Requirements:
  - Deps: `react`, `react-dom`, `react-markdown`, `remark-gfm`, `rehype-highlight` (or `highlight.js`)
    for code blocks.
  - Dev deps: `vite`, `@vitejs/plugin-react`, `typescript`, `@types/react`, `@types/react-dom`,
    `tailwindcss`, `postcss`, `autoprefixer`, `eslint` + TS ESLint plugins.
  - Scripts: `dev` (`vite`, host `127.0.0.1`), `build` (`tsc && vite build`), `preview`,
    `type-check` (`tsc --noEmit`), `lint` (`eslint src --ext .ts,.tsx`).
- Acceptance Criteria: `npm install` resolves; scripts exist for build/lint/type-check.

---

### TASK-032: Vite config
Depends On: TASK-031
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `frontend/vite.config.ts`
- Purpose: Vite + React config bound to localhost with a dev proxy to the backend.
- Requirements:
  - `@vitejs/plugin-react`; `server.host = "127.0.0.1"`, `server.port = 5173`, `strictPort`.
  - Optional dev proxy: `/api`, `/ingest`, `/chat`, `/documents`, `/download`, `/auth`, `/health` →
    `http://127.0.0.1:9100` (or rely on `VITE_API_BASE`); pick one approach consistent with
    `api/client.ts`. Enable proxy `changeOrigin`.
- Acceptance Criteria: `npm run dev` serves on `127.0.0.1:5173`; build works.

---

### TASK-033: TypeScript config
Depends On: TASK-031
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `frontend/tsconfig.json`
- Purpose: TS compiler config for a Vite React app.
- Requirements:
  - `strict: true`, `jsx: react-jsx`, `moduleResolution: bundler`, `target: ES2020`, `lib` incl. DOM,
    `types` for vite/client, `noEmit: true`, include `src`.
- Acceptance Criteria: `tsc --noEmit` runs against `src` with these settings.

---

### TASK-034: Tailwind config
Depends On: TASK-031
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `frontend/tailwind.config.js`
- Purpose: Tailwind content paths + theme.
- Requirements:
  - `content: ["./index.html", "./src/**/*.{ts,tsx}"]`; default theme; can add a `dir`/RTL-friendly
    note for Arabic content.
- Acceptance Criteria: Tailwind classes in components are picked up in the build.

---

### TASK-035: PostCSS config
Depends On: TASK-031
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `frontend/postcss.config.js`
- Purpose: Enable Tailwind + autoprefixer.
- Requirements: Export `plugins: { tailwindcss: {}, autoprefixer: {} }`.
- Acceptance Criteria: `vite build` processes Tailwind directives.

---

### TASK-036: HTML entry
Depends On: TASK-031
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `frontend/index.html`
- Purpose: Vite HTML shell.
- Requirements: `<div id="root">`; `<script type="module" src="/src/main.tsx">`; sensible title;
  `lang`/`dir` set to support both LTR/RTL.
- Acceptance Criteria: Vite builds from this entry.

---

### TASK-037: ESLint config
Depends On: TASK-031
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `frontend/.eslintrc.cjs`
- Purpose: Lint config for TS/React.
- Requirements: Extend recommended TS + React hooks rules; parser `@typescript-eslint/parser`;
  ignore `dist`.
- Acceptance Criteria: `npm run lint` runs without config errors.

---

### TASK-038: Frontend Dockerfile
Depends On: TASK-031
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `frontend/Dockerfile`
- Purpose: Build and serve the frontend.
- Requirements:
  - Multi-stage: node build (`npm ci && npm run build`) → serve `dist` via `vite preview` or a static
    server bound inside container to `0.0.0.0` (compose maps to host `127.0.0.1`).
  - Accept `VITE_API_BASE` at build time.
- Acceptance Criteria: `docker build frontend/` succeeds structurally; serves the built SPA.

---

### TASK-039: Frontend entry (main.tsx)
Depends On: TASK-033, TASK-047
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `frontend/src/main.tsx`
- Purpose: React root render.
- Requirements: Mount `<App/>` into `#root`; import `index.css`.
- Acceptance Criteria: App renders in the browser.

---

### TASK-040: Global styles (index.css)
Depends On: TASK-034, TASK-035
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `frontend/src/index.css`
- Purpose: Tailwind directives + minimal base styles.
- Requirements: `@tailwind base; @tailwind components; @tailwind utilities;` plus a few base rules
  (font, RTL support for Arabic, code-block styling if using highlight.js theme).
- Acceptance Criteria: Styling applies; build succeeds.

---

### TASK-041: Shared TypeScript types
Depends On: TASK-031
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `frontend/src/types.ts`
- Purpose: Mirror backend Pydantic models on the client.
- Requirements: Types for `DocumentOut`, `Citation`, `ChatMessage`, `Intent/EditJob`, `PreviewOut`,
  `HealthOut`, and SSE event shapes (token event, citations event, diff/edit event).
- Acceptance Criteria: Compiles under strict TS; imported by client + components.

---

### TASK-042: API client
Depends On: TASK-041
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `frontend/src/api/client.ts`
- Purpose: Typed fetch wrappers to the backend using `VITE_API_BASE`, credentials included (cookies).
- Requirements:
  - `login/logout/me`, `listDocuments`, `previewDocument`, `deleteDocument`, `uploadDocuments`
    (multipart with progress via `XMLHttpRequest` or fetch), `downloadUrl(jobId)`.
  - `chat()` streaming helper that opens the SSE/stream to `/chat`, yielding token/citation/diff events
    (use `fetch` + `ReadableStream` reader for POST-based SSE, or `EventSource` if the backend also
    supports GET — align with TASK-021's implementation).
  - All requests use `credentials: "include"`; base URL from `import.meta.env.VITE_API_BASE`.
- Acceptance Criteria: Compiles; functions cover every backend endpoint used by the UI.

---

### TASK-043: Streaming chat hook
Depends On: TASK-042
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `frontend/src/hooks/useStreamingChat.ts`
- Purpose: React hook managing chat state, streaming tokens, citations, and edit/diff flow.
- Requirements:
  - Maintain messages, streaming buffer, current citations, and pending edit job (diff + job id).
  - `send(message, targetDocument?)` starts a stream; accumulates tokens; on a citations event attaches
    them to the assistant message; on an edit/diff event surfaces the diff for confirmation.
  - `confirmEdit(jobId)` posts confirmation and exposes the resulting download URL; offers re-ingest.
  - Handle "ambiguous target — ask user which document" responses.
- Acceptance Criteria: Compiles; drives ChatWindow with streaming + edit-confirm behavior.

---

### TASK-044: Login component
Depends On: TASK-042
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `frontend/src/components/Login.tsx`
- Purpose: Password gate (single-user auth).
- Requirements: Password field; calls `client.login`; shows error on 401; on success signals App to
  load the dashboard.
- Acceptance Criteria: Renders; wrong password shows error; success transitions to dashboard.

---

### TASK-045: Sidebar container
Depends On: TASK-046, TASK-048, TASK-049
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `frontend/src/components/Sidebar.tsx`
- Purpose: Left document sidebar composing upload + document list + preview trigger.
- Requirements: Compose `UploadPanel` and `DocumentList`; handle selection to open `DocumentPreview`;
  refresh list after upload/delete.
- Acceptance Criteria: Renders upload + list; reflects add/delete.

---

### TASK-046: Upload panel
Depends On: TASK-042
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `frontend/src/components/UploadPanel.tsx`
- Purpose: Multi-file upload with per-file progress/status.
- Requirements: File input (accept pdf/docx/txt/md); multi-select; show per-file progress and success/
  error; call `client.uploadDocuments`; surface size/type errors from backend.
- Acceptance Criteria: Uploads multiple files; shows progress and per-file status.

---

### TASK-047: App shell / routing
Depends On: TASK-043, TASK-044, TASK-045, TASK-050
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `frontend/src/App.tsx`
- Purpose: Top-level layout: auth gate → dashboard (sidebar + chat), health banner.
- Requirements: On mount call `client.me`; if unauthenticated render `Login`; else render `Sidebar` +
  `ChatWindow`; show a health banner if Ollama unreachable/models missing (from `/health`).
- Acceptance Criteria: Auth gate works; dashboard layout renders sidebar + chat; health warning shows
  when applicable.

---

### TASK-048: Document list
Depends On: TASK-042
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `frontend/src/components/DocumentList.tsx`
- Purpose: List documents with metadata and actions.
- Requirements: Show name, type, size, chunk_count, upload date; actions: preview, delete (confirm),
  and download-latest-edit if applicable; call `client.listDocuments`/`deleteDocument`.
- Acceptance Criteria: Renders list; delete removes the item after backend cascade.

---

### TASK-049: Document preview
Depends On: TASK-042
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `frontend/src/components/DocumentPreview.tsx`
- Purpose: Modal/panel showing extracted text preview.
- Requirements: Fetch `client.previewDocument`; render text (RTL-aware for Arabic); indicate truncation.
- Acceptance Criteria: Opens for a selected doc; shows extracted text.

---

### TASK-050: Chat window
Depends On: TASK-043, TASK-051, TASK-052, TASK-053
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `frontend/src/components/ChatWindow.tsx`
- Purpose: Streaming chat surface wiring the hook to message bubbles, citations, and diff-confirm.
- Requirements: Message list of `MessageBubble`s; input box; uses `useStreamingChat`; renders
  `CitationsPanel` for the active answer and `DiffConfirm` when an edit job is pending; supports
  choosing a target document when the backend asks (ambiguous case).
- Acceptance Criteria: Sends messages, streams tokens, shows citations, and surfaces the diff-confirm
  flow.

---

### TASK-051: Message bubble (markdown + code)
Depends On: TASK-041
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `frontend/src/components/MessageBubble.tsx`
- Purpose: Render a chat message with markdown + syntax-highlighted code blocks.
- Requirements: Use `react-markdown` + `remark-gfm` + `rehype-highlight`; distinguish user/assistant;
  RTL-aware; show a small citations affordance linking to `CitationsPanel`.
- Acceptance Criteria: Renders markdown and code blocks correctly.

---

### TASK-052: Citations panel
Depends On: TASK-041
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `frontend/src/components/CitationsPanel.tsx`
- Purpose: Per-message citations list (source file + page/section + score).
- Requirements: Render `Citation[]`; clicking a citation can open the corresponding `DocumentPreview`.
- Acceptance Criteria: Shows citations for the active answer with file + page/section.

---

### TASK-053: Diff confirm modal
Depends On: TASK-043
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `frontend/src/components/DiffConfirm.tsx`
- Purpose: Show before→after diff and require explicit user confirmation before regenerating.
- Requirements: Render the `diff_text` (monospace, add/remove styling); Confirm button calls
  `confirmEdit(jobId)`; on success show a Download link (`/download/{job_id}`) and an "offer to
  re-ingest as new version" action; Cancel discards the pending job. Note PDF limitation when relevant.
- Acceptance Criteria: Displays diff; confirm produces a working download link; cancel aborts.

---

### TASK-054: Docker Compose orchestration
Depends On: TASK-030, TASK-038, TASK-002
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `docker-compose.yml`
- Purpose: One-file orchestration of backend + frontend + Chroma (assumes Ollama on host).
- Requirements:
  - Services: `backend` (build `backend/`, port published to `127.0.0.1:9100:9100`, env from `.env`,
    volume for `DATA_DIR`), `frontend` (build `frontend/`, published to `127.0.0.1:5173:...`).
  - Chroma runs embedded/persistent inside the backend (volume-mounted `DATA_DIR/chroma`); if a
    separate `chroma` service is used instead, publish only to `127.0.0.1` — document the choice.
  - Backend reaches host Ollama via `host.docker.internal:11434` (add `extra_hosts` on Linux) — keep
    `OLLAMA_BASE_URL` overridable via env; the ONLY external target is Ollama.
  - **All published ports bound to `127.0.0.1`** (never `0.0.0.0`).
- Acceptance Criteria: `docker compose config` validates; ports bound to loopback; volumes persist data.

---

### TASK-055: Makefile (one-command dev)
Depends On: TASK-001, TASK-031, TASK-002
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `Makefile`
- Purpose: Developer entrypoints incl. `make dev`.
- Requirements:
  - Targets: `setup` (create venv + `pip install -r backend/requirements.txt`, `npm install` in
    frontend, copy `.env.example`→`.env` if missing), `dev` (run backend uvicorn on
    `127.0.0.1:9100` and frontend vite on `127.0.0.1:5173` concurrently), `test` (`pytest` in backend),
    `lint` (ruff + eslint), `seed` (`python -m scripts.seed --mock-embeddings`), `compose-up`.
  - Use `.PHONY`; keep commands POSIX-sh friendly.
- Acceptance Criteria: `make dev` starts both services on loopback; other targets map to the documented
  commands.

---

### TASK-056: README
Depends On: TASK-002, TASK-054, TASK-055
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `README.md`
- Purpose: Full setup/run docs + the edit-and-regenerate explainer.
- Requirements:
  - Prerequisites: Python 3.11+, Node 18+, Ollama installed and running at `http://localhost:11434`,
    optional LibreOffice for PDF export.
  - Exact model pulls: `ollama pull qwen3:14b` and `ollama pull bge-m3` (note these are the documented
    defaults, all configurable via `.env`).
  - Setup: copy `.env.example`→`.env`, set `APP_PASSWORD`/`SESSION_SECRET`, `make setup`.
  - Run: `make dev` (or `docker compose up`); URLs (`127.0.0.1:5173` UI, `127.0.0.1:9100` API).
  - Sections: architecture diagram (React ⇄ FastAPI ⇄ SQLite/FS/Chroma/Ollama), capabilities,
    security & privacy (localhost-only, no telemetry, auth), and a detailed **"How the
    edit-and-regenerate flow works"** section (intent routing → surgical edit of preserved original →
    diff → confirm → versioned download → optional re-ingest; PDF limitation note).
  - Testing: `cd backend && pytest` (Ollama mocked; no live model needed).
- Acceptance Criteria: A new user can follow it start-to-finish; documents the exact pull commands and
  the edit flow.

---

### TASK-057: E2E test file (edit-and-regenerate)
Depends On: TASK-047, TASK-050, TASK-053
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `.claude/commands/e2e/test_edit_and_regenerate.md`
- Purpose: Browser E2E script validating the headline UI flow with screenshots.
- Requirements:
  - First read `.claude/commands/test_e2e.md` and `.claude/commands/e2e/test_basic_query.md` IF they
    exist for house format; otherwise follow this self-contained structure.
  - Steps (minimal set, with screenshots at key points):
    1. Start app (`make dev`), open `http://127.0.0.1:5173`, log in with `APP_PASSWORD`. (screenshot)
    2. Upload a sample DOCX (containing "2025" and an "Introduction"); wait for ingestion success.
       (screenshot of doc in sidebar with chunk count)
    3. Ask a grounded question; confirm the streamed answer shows a citation with the correct file +
       page/section. (screenshot of citations panel)
    4. Send: "in the policy DOCX change every 2025 to 2026 and rewrite the introduction"; confirm a
       before→after diff modal appears. (screenshot of diff)
    5. Click Confirm; confirm a Download link appears; download and verify a valid DOCX with 2026 and
       preserved formatting. (screenshot)
    6. Delete the document; confirm it disappears from the sidebar.
  - Note the app must require auth and make no non-localhost calls.
  - Note: this flow requires a live Ollama with the models pulled (unlike unit tests, which mock it).
- Acceptance Criteria: A follow-on agent can execute these steps to validate the feature end-to-end;
  file is listed here as a New File (we are creating the task to author it).

---

### TASK-058: Extend .gitignore
Depends On: none
Parallel: true
Assigned To: file-builder

#### File Work Unit
- File: `.gitignore`
- Purpose: Ignore runtime/build artifacts and secrets (extends the existing bootstrap ignores).
- Requirements:
  - Keep existing entries (`.claude/`, `.orbit/`, `agents/`, `logs/`).
  - Add: `.env`, `backend/.venv/`, `__pycache__/`, `*.pyc`, `backend/data/`, `frontend/node_modules/`,
    `frontend/dist/`, `.pytest_cache/`, `.ruff_cache/`.
  - Never ignore `.env.example`.
- Acceptance Criteria: Secrets and build/data dirs are ignored; `.env.example` is tracked.

---

### TASK-059: Run full validation
Depends On: TASK-024, TASK-027, TASK-028, TASK-029, TASK-047, TASK-056, TASK-058
Parallel: false
Assigned To: file-builder

#### File Work Unit
- File: `specs/build-a-fully-local-privacy-preserving-r-488b4cfb.md`
- Purpose: Final gate — run every command in "## Validation Commands" and record results in this spec
  (append a short "Validation Results" note); fix or file follow-ups for any failure.
- Requirements: Execute the validation block below; ensure zero errors and zero regressions; confirm no
  non-localhost network calls are introduced.
- Acceptance Criteria: All validation commands pass; results recorded.

## Testing Strategy
### Unit Tests
- **Ingestion** (`test_ingestion.py`): magic-byte validation, size cap, original byte-preservation,
  `chunk_count == vector count`.
- **Retrieval + citation** (`test_retrieval_citation.py`): grounded citation content; honest not-found
  path makes no generation call.
- **DOCX edit E2E** (`test_docx_edit.py`): intent → diff (original intact) → confirm → download valid
  edited DOCX with formatting preserved.
- **Security helpers**: covered within the above via `safe_join`/`sanitize_filename`/`detect_mime`
  assertions.
- All tests **mock Ollama** (embeddings, generate, stream, connectivity) — no live model, no network.

### Edge Cases
- File renamed to a wrong extension (magic bytes still enforced).
- Oversized upload (> `MAX_UPLOAD_MB`).
- Path-traversal filenames (`../../etc/passwd`, absolute paths).
- Empty / whitespace-only documents (no chunks).
- Arabic + English mixed content (Unicode-safe chunking + preview + RTL rendering).
- Retrieval below similarity floor → not-found, not hallucination.
- Ambiguous edit target (no/multiple matching docs) → ask the user, never guess.
- PDF edit when `soffice` is unavailable → graceful limitation message.
- Ollama unreachable / models missing → `/health` reports it; app does not crash.
- Delete cascade removes SQLite row + Chroma vectors + on-disk original.
- Unauthenticated access to any protected route → 401.

## Acceptance Criteria
- Mixed Arabic/English PDF + DOCX upload yields a correctly cited answer (right file + page/section).
- Empty/irrelevant retrieval returns the honest "not found in your documents" message (no hallucination).
- "in the policy DOCX change every 2025 to 2026 and rewrite the introduction" → before→after diff →
  confirm → downloadable valid DOCX with original formatting preserved; original file left intact.
- Deleting a document removes its vectors AND its stored original file.
- No network call is made except to local Ollama (`localhost:11434`); all services bound to `127.0.0.1`;
  no telemetry.
- App requires authentication before any document/chat operation.
- Model tags are read from `.env` (`GEN_MODEL`/`EMBED_MODEL`) — none hardcoded.
- All backend tests pass with Ollama mocked (no live model needed).
- `make dev` (or `docker compose up`) starts the full stack on loopback; README documents exact
  `ollama pull qwen3:14b` / `ollama pull bge-m3` and the edit-and-regenerate flow.

## Validation Commands
Execute every command to validate the feature works correctly with zero regressions.

```bash
# --- Backend (from repo root) ---
python3.11 -m venv backend/.venv
. backend/.venv/bin/activate
pip install -r backend/requirements.txt

# Lint + tests (Ollama is mocked in tests; no live model required)
( cd backend && ruff check app tests scripts )
( cd backend && pytest -q )

# Import/boot smoke check (does not require Ollama; must not bind or hang)
( cd backend && python -c "import app.main as m; assert m.app is not None; print('backend import OK')" )

# Seed with mocked embeddings (no live Ollama)
( cd backend && python -m scripts.seed --mock-embeddings )

# --- Frontend (from repo root) ---
( cd frontend && npm install )
( cd frontend && npm run lint )
( cd frontend && npm run type-check )
( cd frontend && npm run build )

# --- Orchestration validation ---
docker compose config >/dev/null && echo "compose config OK"

# --- E2E (requires a live Ollama with models pulled; run manually) ---
# Read .claude/commands/test_e2e.md, then read and execute
# .claude/commands/e2e/test_edit_and_regenerate.md to validate the UI flow end-to-end.
```

## Notes
- **Ollama API endpoints**: verify current Ollama routes at build time — use `/api/tags` (list models),
  `/api/embed` (embeddings; older builds use `/api/embeddings`), and `/api/chat` with `stream=true` for
  generation. Keep the client tolerant of both embed endpoints.
- **Similarity floor**: Chroma returns cosine *distance*; convert to similarity (`1 - distance`) before
  comparing to `SIMILARITY_FLOOR`. Document the mapping in `rag.py` and tune the default.
- **PDF editing** is inherently lossy: the convert→edit→export path via LibreOffice can alter layout;
  surface this clearly in the UI and README. DOCX/TXT/MD are the high-fidelity paths.
- **Never reconstruct files from chunks** for edits — always operate on the preserved original; the
  vector store is only for retrieval.
- **LLM must not emit whole files** for rewrites — send only the target section and insert the returned
  replacement text programmatically.
- **Keep it simple / no decorators** beyond framework-required route registration and Pydantic model
  definitions (per instructions).
- **Extensibility**: the parser/editor dispatch is by `doc_type`; adding a new format means adding a
  parser branch and an editor branch — keep these switchable and isolated.
- Downstream stages must resolve the `whole_repo` scope from the expertise file
  (`.cloudstation/expertise.yaml`) and prefer its (now spec-defined) validation commands.

## Validation Results
_Recorded 2026-08-20 (adw_id ea230f17). Environment note: host has Python 3.10 and
no `python3-venv`/Docker; deps were installed via `pip install --user` and Docker
build was validated structurally. Ollama is mocked in all tests (no live model)._

- `ruff check app tests scripts` → **PASS** (all checks passed).
- `pytest` (backend) → **PASS** — 6 passed (ingestion, retrieval+citation, DOCX
  edit→diff→confirm→download).
- Backend import smoke (`import app.main; app is not None`) → **PASS**.
- `python -m scripts.seed --mock-embeddings` → **PASS** (3 sample docs seeded
  offline).
- Frontend `npm install` → **PASS** (349 packages).
- Frontend `npm run type-check` (`tsc --noEmit`) → **PASS**.
- Frontend `npm run lint` (eslint) → **PASS**.
- Frontend `npm run build` (`tsc && vite build`) → **PASS**.
- `docker compose config` → validated structurally (docker CLI absent): both
  services present; every published port bound to `127.0.0.1`.
- E2E (`.claude/commands/e2e/test_edit_and_regenerate.md`) → authored; requires a
  live Ollama and must be run manually.

No non-localhost network targets are introduced; the sole outbound target is the
local Ollama at `localhost:11434`.
