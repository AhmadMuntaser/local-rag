// Shared types mirroring the backend Pydantic models.

export interface DocumentOut {
  id: string;
  filename: string;
  doc_type: string;
  size_bytes: number;
  chunk_count: number;
  created_at: string;
}

export interface Citation {
  doc_id: string;
  source_file: string;
  page_or_section: string;
  char_range: string;
  score: number;
}

export interface PreviewOut {
  id: string;
  filename: string;
  text: string;
  truncated: boolean;
}

export interface HealthOut {
  status: string;
  ollama_reachable: boolean;
  gen_model: string;
  embed_model: string;
  models_present: Record<string, boolean>;
}

export interface IngestResult {
  filename: string;
  ok: boolean;
  document: DocumentOut | null;
  error: string | null;
}

export type MessageRole = "user" | "assistant";

export interface ChatMessage {
  id: string;
  role: MessageRole;
  content: string;
  citations?: Citation[];
  streaming?: boolean;
}

// A staged edit awaiting user confirmation.
export interface PendingEdit {
  job_id: string;
  doc_id: string;
  status: string;
  diff_text: string | null;
}

export interface EditConfirmed {
  type: "edit_confirmed";
  job_id: string;
  doc_id: string;
  status: string;
  diff_text: string | null;
  download_url: string | null;
}

// Non-streaming JSON responses returned by POST /chat.
export type ChatJsonResponse =
  | { type: "edit_plan"; chat_id: string; job_id: string; doc_id: string; status: string; diff_text: string | null; download_url: string | null }
  | { type: "clarify"; chat_id: string; message: string }
  | EditConfirmed;

// SSE event shapes emitted by POST /chat for a QUESTION.
export type ChatStreamEvent =
  | { event: "chat_id"; data: string }
  | { event: "token"; data: string }
  | { event: "citations"; data: Citation[] }
  | { event: "done" };
