import { ArrowRight, ArrowUp, Database, FileText, Trophy } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useDocDrawer } from "../components/DocumentDrawer";
import { LogoMark } from "../components/Logo";
import { SensitivityBadge } from "../components/ui";
import { api } from "../lib/api";
import { fmtDate } from "../lib/format";
import { usePersona } from "../lib/persona";
import { useAsync } from "../lib/useAsync";

export default function Home() {
  const { persona, current } = usePersona();
  const nav = useNavigate();
  const { open } = useDocDrawer();
  const [q, setQ] = useState("");
  const suggestions = useAsync(api.suggestions, [persona]);
  const recent = useAsync(api.recentDocuments, [persona]);
  const stories = useAsync(api.stories, [persona]);
  const sources = useAsync(api.sources, [persona]);
  const ask = (text: string) => text.trim() && nav(`/assistant?q=${encodeURIComponent(text.trim())}`);

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-8 sm:py-12">
      <section className="relative mb-12 text-center">
        <div className="pointer-events-none absolute inset-x-0 -top-12 mx-auto h-56 max-w-xl rounded-full bg-gradient-to-r from-indigo-300/30 via-purple-300/30 to-fuchsia-300/20 blur-3xl dark:from-indigo-600/20 dark:via-purple-600/20" />
        <div className="relative">
          <div className="mb-4 flex justify-center"><LogoMark size={52} /></div>
          <h1 className="text-4xl font-semibold tracking-tight">Good to see you{current ? `, ${current.name.split(" ")[0]}` : ""}.</h1>
          <p className="mt-2 text-zinc-500">Every clause counts.</p>
          <form className="mx-auto mt-8 max-w-2xl" onSubmit={(e) => { e.preventDefault(); ask(q); }}>
            <div className="flex items-center gap-2 rounded-2xl border border-zinc-200 bg-white p-2 pl-5 shadow-lg shadow-indigo-500/5 focus-within:border-indigo-300 focus-within:ring-4 focus-within:ring-indigo-500/10 dark:border-zinc-700 dark:bg-zinc-900">
              <input autoFocus value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ask about customers, products, policies…" className="flex-1 bg-transparent py-2 text-base outline-none placeholder:text-zinc-400" />
              <button className="grid h-10 w-10 place-items-center rounded-xl bg-indigo-600 text-white hover:bg-indigo-500 disabled:opacity-40" disabled={!q.trim()}><ArrowUp className="h-5 w-5" /></button>
            </div>
          </form>
          <button type="button" onClick={() => nav(`/search${q.trim() ? `?q=${encodeURIComponent(q.trim())}` : ""}`)} className="mt-3 text-xs text-zinc-500 hover:text-indigo-600 dark:hover:text-indigo-400">or search documents directly →</button>
          <div className="mx-auto mt-4 flex max-w-3xl flex-wrap justify-center gap-2">
            {suggestions.data?.map((s) => (
              <button key={s} onClick={() => ask(s)} className="rounded-full border border-zinc-200 bg-white px-3 py-1.5 text-xs text-zinc-600 hover:border-indigo-300 hover:text-indigo-700 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-300">{s}</button>
            ))}
          </div>
        </div>
      </section>

      <div className="grid gap-6 lg:grid-cols-3">
        <section className="card p-5 lg:col-span-2">
          <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold"><FileText className="h-4 w-4 text-indigo-500" />Recently accessed</h2>
          <ul className="divide-y divide-zinc-100 dark:divide-zinc-800">
            {recent.data?.map((d) => (
              <li key={d.id}>
                <button onClick={() => open(d.id)} className="flex w-full items-center gap-3 py-2.5 text-left hover:text-indigo-700 dark:hover:text-indigo-300">
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-medium">{d.title}</span>
                    <span className="text-xs text-zinc-500">{d.department} · {d.doc_type} · {fmtDate(d.doc_date)}</span>
                  </span>
                  <SensitivityBadge value={d.sensitivity} />
                </button>
              </li>
            ))}
          </ul>
        </section>
        <section className="card p-5">
          <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold"><Database className="h-4 w-4 text-indigo-500" />Connected knowledge</h2>
          <ul className="space-y-2">
            {sources.data?.active.map((s) => (
              <li key={s.name} className="flex items-center justify-between text-sm">
                <span className="flex items-center gap-2"><span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />{s.name}</span>
                <span className="whitespace-nowrap text-xs tabular-nums text-zinc-500">{s.documents} docs</span>
              </li>
            ))}
          </ul>
          <Link to="/sources" className="mt-4 inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:underline dark:text-indigo-400">Manage sources <ArrowRight className="h-3 w-3" /></Link>
        </section>
      </div>

      <section className="mt-6">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="flex items-center gap-2 text-sm font-semibold"><Trophy className="h-4 w-4 text-indigo-500" />Featured customer stories</h2>
          <Link to="/stories" className="text-xs font-medium text-indigo-600 hover:underline dark:text-indigo-400">View all</Link>
        </div>
        <div className="grid gap-4 md:grid-cols-3">
          {stories.data?.slice(0, 3).map((d) => (
            <button key={d.id} onClick={() => open(d.id)} className="card p-4 text-left transition-shadow hover:shadow-md">
              <div className="text-[11px] font-medium uppercase tracking-wide text-indigo-600 dark:text-indigo-400">{d.customers[0] ?? d.doc_type}</div>
              <div className="mt-1 line-clamp-2 text-sm font-medium">{d.title.replace(/^[^:]+:\s*/, "")}</div>
              <p className="mt-2 line-clamp-3 text-xs text-zinc-500">{d.summary}</p>
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}
