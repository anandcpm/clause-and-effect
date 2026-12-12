import clsx from "clsx";
import { Check, ChevronDown, ShieldCheck } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { usePersona } from "../lib/persona";

export function PersonaSwitcher() {
  const { persona, setPersona, personas, current } = usePersona();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const h = (e: PointerEvent) => ref.current && !ref.current.contains(e.target as Node) && setOpen(false);
    document.addEventListener("pointerdown", h);
    return () => document.removeEventListener("pointerdown", h);
  }, []);
  return (
    <div className="relative" ref={ref}>
      <button onClick={() => setOpen(!open)} className="flex items-center gap-2 rounded-lg border border-zinc-200 py-1 pl-1 pr-2 text-sm hover:bg-zinc-50 dark:border-zinc-700 dark:hover:bg-zinc-800">
        <span className="grid h-7 w-7 place-items-center rounded-md bg-gradient-to-br from-indigo-500 to-purple-500 text-[11px] font-semibold text-white">{current?.avatar ?? "…"}</span>
        <span className="hidden text-left leading-tight sm:block">
          <span className="block text-xs font-medium">{current?.name}</span>
          <span className="block text-[11px] text-zinc-500">{current?.title}</span>
        </span>
        <ChevronDown className="hidden h-4 w-4 text-zinc-400 sm:block" />
      </button>
      {open && (
        <div className="card absolute right-0 z-40 mt-2 max-h-[calc(100dvh-5rem)] w-80 max-w-[calc(100vw-1.5rem)] overflow-y-auto p-2">
          <div className="flex items-center gap-1.5 px-2 pb-2 pt-1 text-[11px] font-medium uppercase tracking-wide text-zinc-500">
            <ShieldCheck className="h-3.5 w-3.5" />Demo persona · simulated access control
          </div>
          {personas.map((p, i) => (
            <div key={p.id}>
            {p.client && !personas[i - 1]?.client && (
              <div className="mt-1 border-t border-zinc-100 px-2 pb-1 pt-2 text-[11px] font-medium uppercase tracking-wide text-zinc-500 dark:border-zinc-800">Attorney Network · client matters</div>
            )}
            <button onClick={() => { setPersona(p.id); setOpen(false); }}
              className={clsx("flex w-full items-start gap-3 rounded-lg p-2 text-left hover:bg-zinc-50 dark:hover:bg-zinc-800", p.id === persona && "bg-indigo-50/60 dark:bg-indigo-500/10")}>
              <span className="grid h-8 w-8 shrink-0 place-items-center rounded-md bg-gradient-to-br from-indigo-500 to-purple-500 text-xs font-semibold text-white">{p.avatar}</span>
              <span className="flex-1">
                <span className="block text-sm font-medium">{p.title}</span>
                <span className="block text-xs text-zinc-500">{p.description}</span>
              </span>
              {p.id === persona && <Check className="mt-1 h-4 w-4 text-indigo-600" />}
            </button>
            </div>
          ))}
          <p className="px-2 pt-2 text-[11px] leading-relaxed text-zinc-500">Not real authentication. Permissions are enforced by the backend before anything reaches the LLM.</p>
        </div>
      )}
    </div>
  );
}
