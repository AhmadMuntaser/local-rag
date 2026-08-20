import type { PendingEdit } from "../types";

interface Props {
  pending: PendingEdit;
  downloadUrl: string | null;
  busy: boolean;
  onConfirm: (jobId: string) => void;
  onCancel: () => void;
}

function renderDiffLine(line: string, i: number) {
  let cls = "text-slate-600";
  if (line.startsWith("+") && !line.startsWith("+++")) cls = "diff-add";
  else if (line.startsWith("-") && !line.startsWith("---")) cls = "diff-del";
  return (
    <div key={i} className={cls}>
      {line || " "}
    </div>
  );
}

export default function DiffConfirm({
  pending,
  downloadUrl,
  busy,
  onConfirm,
  onCancel,
}: Props) {
  const isLimited = pending.status === "limited";
  const lines = (pending.diff_text ?? "").split("\n");

  return (
    <div className="fixed inset-0 z-30 flex items-center justify-center bg-black/40 p-4">
      <div className="flex max-h-[85vh] w-full max-w-3xl flex-col rounded-lg bg-white shadow-lg">
        <div className="flex items-center justify-between border-b border-slate-200 p-3">
          <h2 className="text-sm font-semibold text-slate-800">
            {isLimited ? "Edit limitation" : "Review changes before regenerating"}
          </h2>
          <button onClick={onCancel} className="text-slate-500 hover:text-slate-800">
            ✕
          </button>
        </div>

        <div className="overflow-y-auto p-4">
          {isLimited ? (
            <p className="text-sm text-amber-700">{pending.diff_text}</p>
          ) : (
            <pre className="rounded bg-slate-50 p-3 font-mono text-xs leading-5">
              {lines.map(renderDiffLine)}
            </pre>
          )}
          {downloadUrl && (
            <div className="mt-3">
              <a
                href={downloadUrl}
                className="inline-block rounded bg-emerald-600 px-3 py-2 text-sm font-medium text-white"
              >
                ⬇ Download regenerated file
              </a>
              <p className="mt-1 text-xs text-slate-500">
                You can re-upload this file to index the new version.
              </p>
            </div>
          )}
        </div>

        {!isLimited && !downloadUrl && (
          <div className="flex justify-end gap-2 border-t border-slate-200 p-3">
            <button
              onClick={onCancel}
              className="rounded border border-slate-300 px-3 py-2 text-sm"
            >
              Cancel
            </button>
            <button
              onClick={() => onConfirm(pending.job_id)}
              disabled={busy}
              className="rounded bg-slate-800 px-3 py-2 text-sm font-medium text-white disabled:opacity-50"
            >
              {busy ? "Generating…" : "Confirm & generate"}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
