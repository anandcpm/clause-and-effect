import { CheckCircle2, Clock, Plug } from "lucide-react";
import { PageHeader, PhaseBadge } from "../components/ui";
import { api } from "../lib/api";
import { usePersona } from "../lib/persona";
import { useAsync } from "../lib/useAsync";

export default function DataSources() {
  const { persona } = usePersona();
  const src = useAsync(api.sources, [persona]);
  return (
    <div className="mx-auto max-w-5xl px-4 py-5 sm:px-8 sm:py-8">
      <PageHeader title="Data Sources" subtitle="Where Clause & Effect's knowledge comes from. Seed sources are static synthetic exports; live connectors are planned." />
      <h2 className="mb-3 text-sm font-semibold">Connected</h2>
      <div className="mb-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {src.data?.active.map((s) => (
          <div key={s.name} className="card p-4">
            <div className="flex items-center justify-between"><span className="font-medium">{s.name}</span><CheckCircle2 className="h-4 w-4 text-emerald-500" /></div>
            <div className="mt-1 text-xs text-zinc-500">{s.documents} documents visible to you · {s.simulated ? "synthetic snapshot" : "uploaded via Knowledge Hub"}</div>
          </div>
        ))}
      </div>
      <h2 className="mb-1 flex items-center gap-2 text-sm font-semibold">Planned live connectors <PhaseBadge phase={4} /></h2>
      <p className="mb-3 text-xs text-zinc-500">Each will implement the common <code>Connector</code> interface (list → fetch → normalise metadata + ACLs → ingest). See ARCHITECTURE.md.</p>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {src.data?.planned.map((s) => (
          <div key={s.name} className="rounded-xl border border-dashed border-zinc-300 p-4 dark:border-zinc-700">
            <div className="flex items-center justify-between"><span className="flex items-center gap-2 font-medium"><Plug className="h-4 w-4 text-zinc-400" />{s.name}</span><Clock className="h-4 w-4 text-zinc-400" /></div>
            <div className="mt-1 text-xs text-zinc-500">{s.description}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
