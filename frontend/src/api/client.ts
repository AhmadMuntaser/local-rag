// Typed fetch wrappers to the backend. All requests include cookies for the
// single-user session. The base URL comes from VITE_API_BASE (empty string
// falls back to same-origin, which works with the Vite dev proxy).

import type {
  ChatJsonResponse,
  ChatStreamEvent,
  DocumentOut,
  HealthOut,
  IngestResult,
  PreviewOut,
} from "../types";

const BASE: string = (import.meta.env.VITE_API_BASE as string | undefined) ?? "";

function url(path: string): string {
  return `${BASE}${path}`;
}

async function json<T>(resp: Response): Promise<T> {
  if (!resp.ok) {
    let detail = resp.statusText;
    try {
      const body = await resp.json();
      detail = body.detail ?? body.error ?? detail;
    } catch {
      /* ignore */
    }
    throw new ApiError(resp.status, String(detail));
  }
  return (await resp.json()) as T;
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

// --- Auth ---

export async function login(password: string): Promise<void> {
  await json(
    await fetch(url("/auth/login"), {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password }),
    }),
  );
}

export async function logout(): Promise<void> {
  await fetch(url("/auth/logout"), { method: "POST", credentials: "include" });
}

export async function me(): Promise<boolean> {
  const resp = await fetch(url("/auth/me"), { credentials: "include" });
  if (!resp.ok) return false;
  const body = (await resp.json()) as { authenticated: boolean };
  return body.authenticated;
}

// --- Health ---

export async function health(): Promise<HealthOut> {
  return json<HealthOut>(await fetch(url("/health"), { credentials: "include" }));
}

// --- Documents ---

export async function listDocuments(): Promise<DocumentOut[]> {
  return json<DocumentOut[]>(
    await fetch(url("/documents"), { credentials: "include" }),
  );
}

export async function previewDocument(docId: string): Promise<PreviewOut> {
  return json<PreviewOut>(
    await fetch(url(`/documents/${docId}/preview`), { credentials: "include" }),
  );
}

export async function deleteDocument(docId: string): Promise<void> {
  const resp = await fetch(url(`/documents/${docId}`), {
    method: "DELETE",
    credentials: "include",
  });
  if (!resp.ok && resp.status !== 204) {
    throw new ApiError(resp.status, "delete failed");
  }
}

// --- Upload with per-request progress (XHR) ---

export function uploadDocuments(
  files: File[],
  onProgress?: (pct: number) => void,
): Promise<IngestResult[]> {
  return new Promise((resolve, reject) => {
    const form = new FormData();
    for (const f of files) form.append("files", f);
    const xhr = new XMLHttpRequest();
    xhr.open("POST", url("/ingest"));
    xhr.withCredentials = true;
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable && onProgress) {
        onProgress(Math.round((e.loaded / e.total) * 100));
      }
    };
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          resolve(JSON.parse(xhr.responseText) as IngestResult[]);
        } catch (err) {
          reject(err);
        }
      } else {
        reject(new ApiError(xhr.status, xhr.responseText || "upload failed"));
      }
    };
    xhr.onerror = () => reject(new ApiError(0, "network error"));
    xhr.send(form);
  });
}

export function downloadUrl(jobId: string): string {
  return url(`/download/${jobId}`);
}

// --- Chat (streaming SSE over POST, or JSON for edits) ---

export interface ChatBody {
  chat_id?: string | null;
  message?: string | null;
  target_document?: string | null;
  confirm_job_id?: string | null;
}

/**
 * POST /chat. For a QUESTION the backend responds with an SSE stream: this
 * helper invokes `onEvent` for each parsed event. For an edit plan / clarify /
 * confirm the backend responds with JSON, returned as the resolved value.
 */
export async function chat(
  body: ChatBody,
  onEvent: (ev: ChatStreamEvent) => void,
): Promise<ChatJsonResponse | null> {
  const resp = await fetch(url("/chat"), {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

  if (!resp.ok) {
    let detail = resp.statusText;
    try {
      const b = await resp.json();
      detail = b.detail ?? b.error ?? detail;
    } catch {
      /* ignore */
    }
    throw new ApiError(resp.status, String(detail));
  }

  const contentType = resp.headers.get("content-type") ?? "";
  if (contentType.includes("application/json")) {
    return (await resp.json()) as ChatJsonResponse;
  }

  // Otherwise treat as an SSE text/event-stream.
  await readSse(resp, onEvent);
  return null;
}

async function readSse(
  resp: Response,
  onEvent: (ev: ChatStreamEvent) => void,
): Promise<void> {
  const reader = resp.body?.getReader();
  if (!reader) return;
  const decoder = new TextDecoder();
  let buffer = "";

  const dispatch = (block: string) => {
    let eventName = "message";
    const dataLines: string[] = [];
    for (const line of block.split("\n")) {
      if (line.startsWith("event:")) eventName = line.slice(6).trim();
      else if (line.startsWith("data:")) dataLines.push(line.slice(5).replace(/^ /, ""));
    }
    const data = dataLines.join("\n");
    switch (eventName) {
      case "chat_id":
        onEvent({ event: "chat_id", data });
        break;
      case "token":
        onEvent({ event: "token", data });
        break;
      case "citations":
        onEvent({ event: "citations", data: JSON.parse(data || "[]") });
        break;
      case "done":
        onEvent({ event: "done" });
        break;
      default:
        break;
    }
  };

  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let sep: number;
    while ((sep = buffer.indexOf("\n\n")) !== -1) {
      const block = buffer.slice(0, sep);
      buffer = buffer.slice(sep + 2);
      if (block.trim()) dispatch(block);
    }
  }
}
