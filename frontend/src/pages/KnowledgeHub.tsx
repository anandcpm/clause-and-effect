import { EyeOff, RefreshCw, Trash2, Upload, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useDocDrawer } from "../components/DocumentDrawer";
import { Empty, PageHeader, SensitivityBadge, StatusPill, Tip } from "../components/ui";
import { api } from "../lib/api";
import { fmtDate } from "../lib/format";
import { usePersona } from "../lib/persona";
import { useAsync } from "../lib/useAsync";

function UploadDialog({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const meta = useAsync(api.meta, []);
  const [file, setFile] = useState<File | null>(null);
  const [form, setForm] = useState({ department: "Legal", doc_type: "Internal Policy", sensitivity: "department", title: "" });
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    Object.entries(form).forEach(([k, v]) => v && fd.append(k, v));
    setBusy(true);
    try { await api.upload(fd); onDone(); onClose(); } catch (err: any) { setError(err.message); } finally { setBusy(false); }
  };
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-zinc-900/30 p-4" onClick={onClose}>
      <form onSubmit={submit} onClick={(e) => e.stopPropagation()} className="card w-full max-w-lg space-y-4 p-6">
        <div className="flex items-center justify-between"><h2 className="text-lg font-semibold">Upload document</h2><button type="button" className="btn-ghost !p-1.5" onClick={onClose}><X className="h-4 w-4" /></button></div>
        <label className="flex cursor-pointer flex-col items-center gap-2 rounded-xl border-2 border-dashed border-zinc-300 p-6 text-sm text-zinc-500 hover:border-indigo-400 dark:border-zinc-700">
          <Upload className="h-6 w-6" />
          {file ? <span className="font-medium text-zinc-800 dark:text-zinc-200">{file.name}</span> : <span>Choose a PDF, DOCX, Markdown or TXT file</span>}
          <input type="file" className="hidden" accept=".pdf,.docx,.md,.markdown,.txt" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
        </label>
        <input className="input" placeholder="Title (optional — detected from the document)" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
        <div className="grid grid-cols-3 gap-3 text-xs">
          {([["department", meta.data?.departments], ["doc_type", meta.data?.doc_types], ["sensitivity", meta.data?.sensitivities]] as const).map(([k, opts]) => (
            <label key={k} className="space-y-1"><span className="font-medium capitalize text-zinc-500">{k.replace("_", " ")}</span>
              <select className="input" value={(form as any)[k]} onChange={(e) => setForm({ ...form, [k]: e.target.value })}>
                {opts?.map((o) => <option key={o}>{o}</option>)}
              </select>
            </label>
          ))}
        </div>
        <p className="text-xs text-zinc-500">Sensitivity drives simulated access: <b>company</b> = everyone, <b>department</b> = roles covering that department, <b>confidential</b> = executives. Privileged client-matter files can't be uploaded here.</p>
        {error && <p className="text-sm text-rose-600">{error}</p>}
        <div className="flex justify-end gap-2"><button type="button" className="btn-ghost" onClick={onClose}>Cancel</button><button className="btn-primary" disabled={!file || busy}>{busy ? "Uploading…" : "Upload & index"}</button></div>
      </form>
    </div>
  );
}

export default function KnowledgeHub() {
  const { persona } = usePersona();
  const { open } = useDocDrawer();
  const docs = useAsync(api.documents, [persona]);
  const [dept, setDept] = useState("");
  const [type, setType] = useState("");
  const [q, setQ] = useState("");
  const [uploading, setUploading] = useState(false);
  const [editable, setEditable] = useState(true); // false on a shared, read-only demo
  useEffect(() => { api.health().then((h) => setEditable(h.document_changes)).catch(() => {}); }, []);

  // Poll while anything is still being indexed.
  const inFlight = docs.data?.documents.some((d) => d.status === "pending" || d.status === "processing");
  useEffect(() => { if (!inFlight) return; const t = setInterval(docs.reload, 1500); return () => clearInterval(t); }, [inFlight, docs.reload]);

  const list = useMemo(() => (docs.data?.documents ?? []).filter((d) =>
    (!dept || d.department === dept) && (!type || d.doc_type === type) &&
    (!q || d.title.toLowerCase().includes(q.toLowerCase()))), [docs.data, dept, type, q]);
  const all = docs.data?.documents ?? [];
  const uniq = (k: "department" | "doc_type") => [...new Set(all.map((d) => d[k]))].sort();
  const totalChunks = all.reduce((n, d) => n + (d.chunk_count || 0), 0);

  return (
    <div className="mx-auto max-w-7xl px-4 py-5 sm:px-8 sm:py-8">
      <PageHeader title="Knowledge Hub" subtitle={editable ? "Browse, upload, index and delete the documents Clause & Effect answers from." : "Browse the documents Clause & Effect answers from."}
        right={editable ? <button className="btn-primary" onClick={() => setUploading(true)}><Upload className="h-4 w-4" />Upload document</button>
          : <span className="chip" title="Uploads, deletes and re-indexing are turned off so every visitor sees the same documents.">Read-only shared demo</span>} />
      <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[["Documents visible", all.length], ["Chunks indexed", totalChunks], ["Departments", uniq("department").length], ["Hidden by access control", docs.data?.hidden_count ?? 0]].map(([l, v]) => (
          <div key={l} className="card p-4"><div className="text-xs text-zinc-500">{l === "Chunks indexed" ? <Tip text="Documents are split into overlapping passages ('chunks'). Each chunk is embedded as a vector so the assistant can retrieve just the relevant part.">{l}</Tip> : l}</div><div className="mt-1 text-2xl font-semibold tabular-nums">{v}</div></div>
        ))}
      </div>
      <div className="mb-3 flex flex-wrap gap-2">
        <input className="input !w-64" placeholder="Filter by title…" value={q} onChange={(e) => setQ(e.target.value)} />
        <select className="input !w-48" value={dept} onChange={(e) => setDept(e.target.value)}><option value="">All departments</option>{uniq("department").map((d) => <option key={d}>{d}</option>)}</select>
        <select className="input !w-56" value={type} onChange={(e) => setType(e.target.value)}><option value="">All document types</option>{uniq("doc_type").map((d) => <option key={d}>{d}</option>)}</select>
        {!!docs.data?.hidden_count && <span className="chip self-center"><EyeOff className="h-3 w-3" />{docs.data.hidden_count} documents hidden for your role</span>}
      </div>
      {docs.error && <Empty>Could not load documents: {docs.error}. Is the backend running on port 8000?</Empty>}
      <div className="card overflow-x-auto">
        <table className="w-full min-w-[720px] text-sm">
          <thead className="bg-zinc-50 text-left text-xs text-zinc-500 dark:bg-zinc-900">
            <tr>{["Document", "Department", "Access", "Source", "Status", "Chunks", "Indexed", ""].map((h) => <th key={h} className="px-4 py-2.5 font-medium">{h}</th>)}</tr>
          </thead>
          <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800">
            {list.map((d) => (
              <tr key={d.id} className="hover:bg-zinc-50/60 dark:hover:bg-zinc-800/30">
                <td className="max-w-sm px-4 py-2.5">
                  <button className="block truncate text-left font-medium hover:text-indigo-600" onClick={() => open(d.id)} title={d.title}>{d.title}</button>
                  <span className="text-xs text-zinc-500">{d.doc_type} · .{d.file_type}</span>
                </td>
                <td className="px-4 py-2.5 text-zinc-600 dark:text-zinc-300">{d.department}</td>
                <td className="px-4 py-2.5"><SensitivityBadge value={d.sensitivity} /></td>
                <td className="px-4 py-2.5 text-xs text-zinc-500">{d.source}</td>
                <td className="px-4 py-2.5"><span title={d.error}><StatusPill status={d.status} /></span></td>
                <td className="px-4 py-2.5 tabular-nums">{d.chunk_count}</td>
                <td className="px-4 py-2.5 text-xs text-zinc-500">{fmtDate(d.indexed_at)}</td>
                <td className="px-4 py-2.5 text-right whitespace-nowrap">
                  {editable && <>
                  <button className="p-1 text-zinc-400 hover:text-indigo-600" title="Re-index" onClick={async () => { await api.reindex(d.id); docs.reload(); }}><RefreshCw className="h-4 w-4" /></button>
                  <button className="p-1 text-zinc-400 hover:text-rose-600" title="Delete" onClick={async () => { if (confirm(`Delete "${d.title}" and its vectors?`)) { await api.deleteDocument(d.id); docs.reload(); } }}><Trash2 className="h-4 w-4" /></button>
                  </>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {!list.length && !docs.loading && <div className="p-8 text-center text-sm text-zinc-500">No documents match.</div>}
      </div>
      {uploading && <UploadDialog onClose={() => setUploading(false)} onDone={docs.reload} />}
    </div>
  );
}
