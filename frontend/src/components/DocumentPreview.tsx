import { useEffect, useState } from "react";
import * as api from "../api/client";
import type { PreviewOut } from "../types";

interface Props {
  docId: string;
  onClose: () => void;
}

export default function DocumentPreview({ docId, onClose }: Props) {
  const [preview, setPreview] = useState<PreviewOut | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .previewDocument(docId)
      .then((p) => {
        if (!cancelled) setPreview(p);
      })
      .catch((err) => setError(err instanceof Error ? err.message : String(err)));
    return () => {
      cancelled = true;
    };
  }, [docId]);

  return (
    <div className="fixed inset-0 z-20 flex items-center justify-center bg-black/40 p-4">
      <div className="flex max-h-[80vh] w-full max-w-2xl flex-col rounded-lg bg-white shadow-lg">
        <div className="flex items-center justify-between border-b border-slate-200 p-3">
          <h2 className="text-sm font-semibold text-slate-800">
            {preview?.filename ?? "Preview"}
          </h2>
          <button onClick={onClose} className="text-slate-500 hover:text-slate-800">
            ✕
          </button>
        </div>
        <div className="overflow-y-auto p-4">
          {error && <p className="text-sm text-red-600">{error}</p>}
          {!preview && !error && <p className="text-sm text-slate-400">Loading…</p>}
          {preview && (
            <pre
              className="whitespace-pre-wrap break-words text-sm text-slate-700"
              style={{ unicodeBidi: "plaintext" }}
            >
              {preview.text}
              {preview.truncated ? "\n\n… (truncated)" : ""}
            </pre>
          )}
        </div>
      </div>
    </div>
  );
}
