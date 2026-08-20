import type { Citation } from "../types";

interface Props {
  citations: Citation[];
  onOpenDoc?: (docId: string) => void;
}

export default function CitationsPanel({ citations, onOpenDoc }: Props) {
  if (!citations || citations.length === 0) return null;
  return (
    <div className="mt-2 rounded border border-slate-200 bg-slate-50 p-2">
      <div className="mb-1 text-xs font-semibold text-slate-500">Sources</div>
      <ul className="space-y-1">
        {citations.map((c, i) => (
          <li key={i} className="text-xs text-slate-600">
            <button
              className="underline hover:text-slate-900"
              onClick={() => onOpenDoc?.(c.doc_id)}
            >
              {c.source_file}
            </button>{" "}
            — {c.page_or_section}{" "}
            <span className="text-slate-400">({c.score.toFixed(2)})</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
