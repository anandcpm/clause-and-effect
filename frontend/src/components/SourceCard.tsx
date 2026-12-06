import clsx from "clsx";
import { ChevronDown, ExternalLink, ShieldAlert } from "lucide-react";
import { useState } from "react";
import { pct } from "../lib/format";
import type { Source } from "../lib/types";
import { useDocDrawer } from "./DocumentDrawer";
import { SensitivityBadge } from "./ui";

export function SourceCard({ s, defaultOpen = false }: { s: Source; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(defaultOpen);
  const { open: openDoc } = useDocDrawer();
  return (
    <div id={`source-${s.n}`} className={clsx("rounded-lg border text-sm transition-colors", s.cited ? "border-indigo-200 bg-indigo-50/40 dark:border-indigo-500/30 dark:bg-indigo-500/5" : "border-zinc-200 dark:border-zinc-800")}>
      <button className="flex w-full items-center gap-3 p-2.5 text-left" onClick={() => setOpen(!open)}>
        <span className={clsx("grid h-5 w-5 shrink-0 place-items-center rounded-md text-[10px] font-semibold", s.cited ? "bg-indigo-600 text-white" : "bg-zinc-200 text-zinc-600 dark:bg-zinc-700 dark:text-zinc-300")}>{s.n}</span>
        <span className="min-w-0 flex-1">
          <span className="flex items-center gap-1.5 truncate font-medium">{s.title}
            {s.flagged && <span title="This passage contains text that looks like instructions to an AI (possible prompt injection). It was passed to the model as data only." className="inline-flex shrink-0 items-center gap-0.5 rounded bg-amber-100 px-1 text-[10px] font-medium text-amber-800 dark:bg-amber-500/20 dark:text-amber-300"><ShieldAlert className="h-3 w-3" />injection?</span>}
          </span>
          <span className="block truncate text-xs text-zinc-500">{s.department} · {s.doc_type}{s.heading ? ` · ${s.heading}` : ""}</span>
        </span>
        <span className="flex items-center gap-2" title="Cosine similarity between your question and this passage (higher = closer in meaning)">
          <span className="h-1.5 w-12 overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-700">
            <span className="block h-full rounded-full bg-indigo-500" style={{ width: pct(Math.max(0, Math.min(1, s.similarity))) }} />
          </span>
          <span className="w-8 text-right text-xs tabular-nums text-zinc-500">{s.similarity.toFixed(2)}</span>
        </span>
        <ChevronDown className={clsx("h-4 w-4 text-zinc-400 transition-transform", open && "rotate-180")} />
      </button>
      {open && (
        <div className="border-t border-zinc-200 px-3 pb-3 pt-2 dark:border-zinc-800">
          <p className="whitespace-pre-wrap text-xs leading-relaxed text-zinc-600 dark:text-zinc-400">{s.excerpt}</p>
          <div className="mt-2 flex items-center justify-between">
            <span className="flex items-center gap-2 text-[11px] text-zinc-500"><SensitivityBadge value={s.sensitivity} />{s.source} · chunk #{s.chunk_index}{!s.cited && " · retrieved, not cited"}</span>
            <button className="btn-ghost !px-2 !py-1 text-xs" onClick={() => openDoc(s.document_id, s.excerpt)}><ExternalLink className="h-3.5 w-3.5" />Open document</button>
          </div>
        </div>
      )}
    </div>
  );
}
