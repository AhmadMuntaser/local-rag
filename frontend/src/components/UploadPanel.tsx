import { useRef, useState } from "react";
import * as api from "../api/client";
import type { IngestResult } from "../types";

interface Props {
  onUploaded: () => void;
}

export default function UploadPanel({ onUploaded }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [progress, setProgress] = useState<number | null>(null);
  const [results, setResults] = useState<IngestResult[]>([]);

  async function handleFiles(files: FileList | null) {
    if (!files || files.length === 0) return;
    setResults([]);
    setProgress(0);
    try {
      const res = await api.uploadDocuments(Array.from(files), setProgress);
      setResults(res);
      onUploaded();
    } catch (err) {
      setResults([
        {
          filename: "upload",
          ok: false,
          document: null,
          error: err instanceof Error ? err.message : String(err),
        },
      ]);
    } finally {
      setProgress(null);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  return (
    <div className="border-b border-slate-200 p-3">
      <input
        ref={inputRef}
        type="file"
        multiple
        accept=".pdf,.docx,.txt,.md"
        onChange={(e) => handleFiles(e.target.files)}
        className="block w-full text-sm text-slate-600 file:mr-2 file:rounded file:border-0 file:bg-slate-800 file:px-3 file:py-1 file:text-white"
      />
      {progress !== null && (
        <div className="mt-2 h-2 w-full rounded bg-slate-200">
          <div
            className="h-2 rounded bg-emerald-500 transition-all"
            style={{ width: `${progress}%` }}
          />
        </div>
      )}
      {results.length > 0 && (
        <ul className="mt-2 space-y-1 text-xs">
          {results.map((r, i) => (
            <li key={i} className={r.ok ? "text-emerald-700" : "text-red-600"}>
              {r.ok
                ? `✓ ${r.document?.filename} (${r.document?.chunk_count} chunks)`
                : `✗ ${r.filename}: ${r.error}`}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
