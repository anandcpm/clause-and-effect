import { useDocDrawer } from "../components/DocumentDrawer";
import { PageHeader } from "../components/ui";
import { api } from "../lib/api";
import { fmtDate } from "../lib/format";
import { usePersona } from "../lib/persona";
import { useAsync } from "../lib/useAsync";

export default function CustomerStories() {
  const { persona } = usePersona();
  const { open } = useDocDrawer();
  const stories = useAsync(api.stories, [persona]);
  return (
    <div className="mx-auto max-w-6xl px-4 py-5 sm:px-8 sm:py-8">
      <PageHeader title="Customer Stories" subtitle="Success stories, case studies and sales wins (synthetic) — great raw material for proof points." />
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {stories.data?.map((d) => (
          <button key={d.id} onClick={() => open(d.id)} className="card flex flex-col p-5 text-left transition-shadow hover:shadow-md">
            <span className="mb-3 w-fit rounded-md bg-indigo-50 px-2 py-0.5 text-[11px] font-medium text-indigo-700 dark:bg-indigo-500/10 dark:text-indigo-300">{d.doc_type}</span>
            <span className="text-base font-semibold leading-snug">{d.customers[0] ?? d.title}</span>
            <span className="mt-1 text-sm text-zinc-500">{d.title.replace(/^[^:]+:\s*/, "")}</span>
            <p className="mt-3 line-clamp-3 flex-1 text-xs leading-relaxed text-zinc-500">{d.summary}</p>
            <div className="mt-4 flex flex-wrap gap-1">{d.products.slice(0, 3).map((p) => <span key={p} className="chip">{p}</span>)}</div>
            <span className="mt-3 text-[11px] text-zinc-400">{d.author} · {fmtDate(d.doc_date)}</span>
          </button>
        ))}
      </div>
    </div>
  );
}
