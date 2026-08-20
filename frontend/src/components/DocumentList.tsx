import { useEffect, useState } from "react";
import * as api from "../api/client";
import type { DocumentOut } from "../types";

interface Props {
  refreshKey: number;
  onPreview: (docId: string) => void;
  onChanged: () => void;
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function DocumentList({ refreshKey, onPreview, onChanged }: Props) {
  const [docs, setDocs] = useState<DocumentOut[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .listDocuments()
      .then((d) => {
        if (!cancelled) setDocs(d);
      })
      .catch((err) => setError(err instanceof Error ? err.message : String(err)));
    return () => {
      cancelled = true;
    };
  }, [refreshKey]);

  async function remove(docId: string) {
    if (!confirm("Delete this document and its index?")) return;
    try {
      await api.deleteDocument(docId);
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  return (
    <div className="flex-1 overflow-y-auto p-2">
      {error && <p className="p-2 text-xs text-red-600">{error}</p>}
      {docs.length === 0 && (
        <p className="p-2 text-xs text-slate-400">No documents yet.</p>
      )}
      <ul className="space-y-1">
        {docs.map((d) => (
          <li
            key={d.id}
            className="rounded border border-slate-200 p-2 text-sm hover:bg-slate-50"
          >
            <div className="font-medium text-slate-800">{d.filename}</div>
            <div className="text-xs text-slate-500">
              {d.doc_type.toUpperCase()} · {formatSize(d.size_bytes)} ·{" "}
              {d.chunk_count} chunks
            </div>
            <div className="mt-1 flex gap-2 text-xs">
              <button
                onClick={() => onPreview(d.id)}
                className="text-slate-600 underline"
              >
                Preview
              </button>
              <button
                onClick={() => remove(d.id)}
                className="text-red-600 underline"
              >
                Delete
              </button>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
