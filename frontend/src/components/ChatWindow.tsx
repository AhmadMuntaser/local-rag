import { useEffect, useRef, useState } from "react";
import { useStreamingChat } from "../hooks/useStreamingChat";
import DiffConfirm from "./DiffConfirm";
import MessageBubble from "./MessageBubble";

export default function ChatWindow() {
  const chat = useStreamingChat();
  const [input, setInput] = useState("");
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [chat.messages]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const text = input;
    setInput("");
    await chat.send(text);
  }

  return (
    <main className="flex flex-1 flex-col bg-slate-100">
      <div className="flex-1 space-y-3 overflow-y-auto p-4">
        {chat.messages.length === 0 && (
          <p className="text-center text-sm text-slate-400">
            Ask a question about your documents, or request an edit
            (e.g. “change every 2025 to 2026 and rewrite the introduction”).
          </p>
        )}
        {chat.messages.map((m) => (
          <MessageBubble key={m.id} message={m} />
        ))}
        {chat.error && (
          <p className="rounded bg-red-50 p-2 text-sm text-red-600">{chat.error}</p>
        )}
        <div ref={endRef} />
      </div>

      <form onSubmit={submit} className="flex gap-2 border-t border-slate-200 bg-white p-3">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Type a message…"
          disabled={chat.busy}
          className="flex-1 rounded border border-slate-300 px-3 py-2 text-sm"
          style={{ unicodeBidi: "plaintext" }}
        />
        <button
          type="submit"
          disabled={chat.busy || !input.trim()}
          className="rounded bg-slate-800 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
        >
          Send
        </button>
      </form>

      {chat.pendingEdit && (
        <DiffConfirm
          pending={chat.pendingEdit}
          downloadUrl={chat.downloadUrl}
          busy={chat.busy}
          onConfirm={chat.confirmEdit}
          onCancel={chat.cancelEdit}
        />
      )}
    </main>
  );
}
