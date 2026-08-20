import { useState } from "react";
import DocumentList from "./DocumentList";
import DocumentPreview from "./DocumentPreview";
import UploadPanel from "./UploadPanel";

export default function Sidebar() {
  const [refreshKey, setRefreshKey] = useState(0);
  const [previewId, setPreviewId] = useState<string | null>(null);

  const refresh = () => setRefreshKey((k) => k + 1);

  return (
    <aside className="flex w-72 flex-col border-r border-slate-200 bg-white">
      <div className="border-b border-slate-200 p-3">
        <h2 className="text-sm font-semibold text-slate-700">Documents</h2>
      </div>
      <UploadPanel onUploaded={refresh} />
      <DocumentList
        refreshKey={refreshKey}
        onPreview={setPreviewId}
        onChanged={refresh}
      />
      {previewId && (
        <DocumentPreview docId={previewId} onClose={() => setPreviewId(null)} />
      )}
    </aside>
  );
}
