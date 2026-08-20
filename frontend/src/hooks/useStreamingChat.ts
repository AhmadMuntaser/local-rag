// React hook managing chat state: streaming tokens, citations, and the
// edit/diff confirmation flow.

import { useCallback, useRef, useState } from "react";
import * as api from "../api/client";
import type { ChatMessage, Citation, PendingEdit } from "../types";

let idCounter = 0;
function nextId(): string {
  idCounter += 1;
  return `m${idCounter}-${Date.now()}`;
}

export interface UseStreamingChat {
  messages: ChatMessage[];
  busy: boolean;
  error: string | null;
  pendingEdit: PendingEdit | null;
  downloadUrl: string | null;
  send: (message: string, targetDocument?: string | null) => Promise<void>;
  confirmEdit: (jobId: string) => Promise<void>;
  cancelEdit: () => void;
}

export function useStreamingChat(): UseStreamingChat {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pendingEdit, setPendingEdit] = useState<PendingEdit | null>(null);
  const [downloadUrl, setDownloadUrl] = useState<string | null>(null);
  const chatIdRef = useRef<string | null>(null);

  const appendUser = useCallback((content: string) => {
    setMessages((m) => [...m, { id: nextId(), role: "user", content }]);
  }, []);

  const send = useCallback(
    async (message: string, targetDocument?: string | null) => {
      if (!message.trim() || busy) return;
      setError(null);
      setDownloadUrl(null);
      appendUser(message);

      const assistantId = nextId();
      setBusy(true);

      let citations: Citation[] | undefined;
      let streamedAny = false;

      try {
        const json = await api.chat(
          {
            chat_id: chatIdRef.current,
            message,
            target_document: targetDocument ?? null,
          },
          (ev) => {
            switch (ev.event) {
              case "chat_id":
                chatIdRef.current = ev.data;
                break;
              case "token":
                if (!streamedAny) {
                  streamedAny = true;
                  setMessages((m) => [
                    ...m,
                    { id: assistantId, role: "assistant", content: "", streaming: true },
                  ]);
                }
                setMessages((m) =>
                  m.map((msg) =>
                    msg.id === assistantId
                      ? { ...msg, content: msg.content + ev.data }
                      : msg,
                  ),
                );
                break;
              case "citations":
                citations = ev.data;
                setMessages((m) =>
                  m.map((msg) =>
                    msg.id === assistantId ? { ...msg, citations } : msg,
                  ),
                );
                break;
              case "done":
                setMessages((m) =>
                  m.map((msg) =>
                    msg.id === assistantId ? { ...msg, streaming: false } : msg,
                  ),
                );
                break;
            }
          },
        );

        // Non-streaming (edit plan / clarify / confirm) JSON response.
        if (json) {
          if (json.type === "clarify") {
            chatIdRef.current = json.chat_id;
            setMessages((m) => [
              ...m,
              { id: nextId(), role: "assistant", content: json.message },
            ]);
          } else if (json.type === "edit_plan") {
            chatIdRef.current = json.chat_id;
            setPendingEdit({
              job_id: json.job_id,
              doc_id: json.doc_id,
              status: json.status,
              diff_text: json.diff_text,
            });
            setMessages((m) => [
              ...m,
              {
                id: nextId(),
                role: "assistant",
                content: "I prepared an edit. Review the diff and confirm to generate the new version.",
              },
            ]);
          }
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : String(err));
      } finally {
        setBusy(false);
      }
    },
    [busy, appendUser],
  );

  const confirmEdit = useCallback(async (jobId: string) => {
    setBusy(true);
    setError(null);
    try {
      const json = await api.chat({ confirm_job_id: jobId }, () => {});
      if (json && json.type === "edit_confirmed" && json.download_url) {
        setDownloadUrl(api.downloadUrl(jobId));
        setPendingEdit(null);
        setMessages((m) => [
          ...m,
          {
            id: nextId(),
            role: "assistant",
            content: "Done — your regenerated file is ready to download.",
          },
        ]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }, []);

  const cancelEdit = useCallback(() => {
    setPendingEdit(null);
  }, []);

  return {
    messages,
    busy,
    error,
    pendingEdit,
    downloadUrl,
    send,
    confirmEdit,
    cancelEdit,
  };
}
