import { FileText, Lock, X } from "lucide-react";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { api } from "../lib/api";
import { fmtDate } from "../lib/format";
import type { DocumentMeta } from "../lib/types";
import { SensitivityBadge } from "./ui";

const Ctx = createContext<{ open: (id: string, highlight?: string) => void }>({ open: () => {} });
export const useDocDrawer = () => useContext(Ctx);

export function DocumentDrawerProvider({ children }: { children: ReactNode }) {
  const [target, setTarget] = useState<{ id: string; highlight?: string } | null>(null);
  const [doc, setDoc] = useState<DocumentMeta | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!target) return;
    setDoc(null); setError(null);
    api.document(target.id).then(setDoc).catch((e) => setError(e.message));
  }, [target]);

  useEffect(() => {
    const h = (e: KeyboardEvent) => e.key === "Escape" && setTarget(null);
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, []);

  return (
    <Ctx.Provider value={{ open: (id, highlight) => setTarget({ id, highlight }) }}>
      {children}
      {target && (
        <div className="fixed inset-0 z-50 flex justify-end bg-zinc-900/30 backdrop-blur-[1px]" onClick={() => setTarget(null)}>
          <div className="flex h-full w-full max-w-2xl flex-col bg-white shadow-2xl dark:bg-zinc-900" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-start justify-between gap-4 border-b border-zinc-200 p-5 dark:border-zinc-800">
              <div className="min-w-0">
                <div className="mb-1 flex items-center gap-2 text-xs text-zinc-500"><FileText className="h-3.5 w-3.5" />{doc?.doc_type ?? "Document"}</div>
                <h2 className="text-lg font-semibold leading-snug">{doc?.title ?? (error ? "Unavailable" : "Loading…")}</h2>
                {doc && (
                  <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-zinc-500">
                    <span className="chip">{doc.department}</span>
                    <SensitivityBadge value={doc.sensitivity} />
                    {doc.client && <><span className="font-medium text-violet-700 dark:text-violet-300">Client: {doc.client}</span>·</>}<span>{doc.source}</span>·<span>{doc.author}</span>·<span>{fmtDate(doc.doc_date)}</span>
                  </div>
                )}
              </div>
              <button className="btn-ghost !p-2" onClick={() => setTarget(null)}><X className="h-4 w-4" /></button>
            </div>
            <div className="flex-1 overflow-y-auto p-6">
              {error && <div className="flex items-center gap-2 rounded-lg bg-rose-50 p-4 text-sm text-rose-700 dark:bg-rose-500/10 dark:text-rose-300"><Lock className="h-4 w-4" />{error}</div>}
              {target.highlight && doc && (
                <div className="mb-5 rounded-lg border-l-4 border-indigo-500 bg-indigo-50 p-3 text-sm dark:bg-indigo-500/10">
                  <div className="mb-1 text-[11px] font-medium uppercase tracking-wide text-indigo-600 dark:text-indigo-300">Passage used in the answer</div>
                  <div className="whitespace-pre-wrap text-zinc-700 dark:text-zinc-300">{target.highlight}</div>
                </div>
              )}
              {doc?.content && (
                <article className="prose prose-sm prose-zinc max-w-none dark:prose-invert prose-headings:tracking-tight prose-a:text-indigo-600">
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>{doc.content}</ReactMarkdown>
                </article>
              )}
            </div>
          </div>
        </div>
      )}
    </Ctx.Provider>
  );
}
