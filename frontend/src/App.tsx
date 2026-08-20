import { useEffect, useState } from "react";
import * as api from "./api/client";
import ChatWindow from "./components/ChatWindow";
import Login from "./components/Login";
import Sidebar from "./components/Sidebar";
import type { HealthOut } from "./types";

export default function App() {
  const [authed, setAuthed] = useState<boolean | null>(null);
  const [health, setHealth] = useState<HealthOut | null>(null);

  useEffect(() => {
    api.me().then(setAuthed).catch(() => setAuthed(false));
  }, []);

  useEffect(() => {
    if (authed) {
      api.health().then(setHealth).catch(() => setHealth(null));
    }
  }, [authed]);

  if (authed === null) {
    return (
      <div className="flex min-h-screen items-center justify-center text-slate-400">
        Loading…
      </div>
    );
  }

  if (!authed) {
    return <Login onSuccess={() => setAuthed(true)} />;
  }

  const modelsMissing =
    health && health.ollama_reachable
      ? Object.values(health.models_present).some((v) => !v)
      : false;

  return (
    <div className="flex h-screen flex-col">
      {health && (!health.ollama_reachable || modelsMissing) && (
        <div className="bg-amber-100 px-4 py-2 text-sm text-amber-800">
          {!health.ollama_reachable
            ? "⚠ Ollama is not reachable. Start it at " +
              "http://localhost:11434 to enable chat and editing."
            : `⚠ Missing model(s): pull ${health.gen_model} / ${health.embed_model}.`}
        </div>
      )}
      <div className="flex flex-1 overflow-hidden">
        <Sidebar />
        <ChatWindow />
      </div>
    </div>
  );
}
