import clsx from "clsx";
import { EyeOff, FileText, Search as SearchIcon, X } from "lucide-react";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { useSearchParams } from "react-router-dom";
import { useDocDrawer } from "../components/DocumentDrawer";
import { PageHeader, SensitivityBadge, Tip } from "../components/ui";
import { api } from "../lib/api";
import { fmtDate } from "../lib/format";
import { usePersona } from "../lib/persona";
import type { SearchMode, SearchResponse, SearchResult } from "../lib/types";
import { useAsync } from "../lib/useAsync";

type View = SearchMode | "compare";
const MODES: SearchMode[] = ["hybrid", "keyword", "semantic"];

const MODE_INFO: Record<View, { label: string; tip: string }> = {
  hybrid: { label: "Hybrid", tip: "Runs keyword and semantic search, then merges the two ranked lists with Reciprocal Rank Fusion. Usually the best default." },
  keyword: { label: "Keyword", tip: "Classic full-text search (BM25). Matches your exact words (with light stemming). Best for names, codes and jargon — but 'vacation' won't find 'PTO'." },
  semantic: { label: "Semantic", tip: "Vector search: compares the meaning of your query with each passage using embeddings. Finds paraphrases, can miss rare exact terms." },
  compare: { label: "Compare all", tip: "Runs all three modes side by side so you can see where they agree and differ." },
};

const EXAMPLES = [
  { q: "REJECT TEST LLC", why: "an exact code — keyword shines" },
  { q: "Why did Orbitkite pick us over LawLoop?", why: "names + intent — hybrid" },
  { q: "how fast must we respond to a Sev-1", why: "a question in natural language" },
  { q: "revenue gross margin ARR", why: "try it as Sales Rep vs Executive" },
];

function Highlight({ text, stems }: { text: string; stems: string[] }) {
  if (!stems.length) return <>{text}</>;
  const esc = stems.map((s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const re = new RegExp(`\\b((?:${esc.join("|")})[a-z0-9]*)`, "gi");
  const out: ReactNode[] = [];
  let last = 0;
  for (const m of text.matchAll(re)) {
    out.push(text.slice(last, m.index), <mark key={m.index} className="rounded bg-amber-200/70 px-0.5 text-inherit dark:bg-amber-400/30">{m[0]}</mark>);
    last = (m.index ?? 0) + m[0].length;
  }
  out.push(text.slice(last));
  return <>{out}</>;
}

function scoreLabel(mode: SearchMode, r: SearchResult) {
  if (mode === "keyword") return { value: r.score.toFixed(2), name: "BM25" };
  if (mode === "semantic") return { value: r.score.toFixed(2), name: "similarity" };
  return { value: r.score.toFixed(4), name: "RRF" };
}

function RankBadges({ r }: { r: SearchResult }) {
  return (
    <span className="flex gap-1 text-[10px]">
      <span title="Position in the keyword (BM25) list" className={clsx("rounded px-1.5 py-0.5", r.keyword_rank ? "bg-sky-100 text-sky-800 dark:bg-sky-500/20 dark:text-sky-200" : "bg-zinc-100 text-zinc-400 dark:bg-zinc-800")}>KW {r.keyword_rank ? `#${r.keyword_rank}` : "—"}</span>
      <span title="Position in the semantic (vector) list" className={clsx("rounded px-1.5 py-0.5", r.semantic_rank ? "bg-violet-100 text-violet-800 dark:bg-violet-500/20 dark:text-violet-200" : "bg-zinc-100 text-zinc-400 dark:bg-zinc-800")}>SEM {r.semantic_rank ? `#${r.semantic_rank}` : "—"}</span>
    </span>
  );
}

function ResultCard({ r, res }: { r: SearchResult; res: SearchResponse }) {
  const { open } = useDocDrawer();
  const s = scoreLabel(res.mode, r);
  return (
    <div className="card p-4">
      <div className="flex items-start gap-4">
        <div className="min-w-0 flex-1">
          <button onClick={() => open(r.document_id, r.passage)} className="text-left text-[15px] font-semibold leading-snug hover:text-indigo-600 dark:hover:text-indigo-400">{r.title}</button>
          <div className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-zinc-500">
            <span className="chip">{r.department}</span><span>{r.doc_type}</span>·<span>{r.source}</span>·<span>{fmtDate(r.doc_date)}</span>
            <SensitivityBadge value={r.sensitivity} />
          </div>
          {r.heading && <div className="mt-2 text-xs font-medium text-zinc-500">§ {r.heading}</div>}
          <p className="mt-1 whitespace-pre-line text-sm leading-relaxed text-zinc-700 dark:text-zinc-300"><Highlight text={r.excerpt} stems={res.highlight} /></p>
          {r.more_passages > 0 && <div className="mt-2 text-xs text-zinc-500">+{r.more_passages} more matching passage{r.more_passages > 1 ? "s" : ""} in this document</div>}
        </div>
        <div className="flex shrink-0 flex-col items-end gap-1.5 text-right">
          <div className="tabular-nums"><span className="text-lg font-semibold">{s.value}</span><span className="ml-1 text-[11px] text-zinc-500">{s.name}</span></div>
          <RankBadges r={r} />
          {r.similarity != null && res.mode !== "semantic" && <span className="text-[10px] tabular-nums text-zinc-400">sim {r.similarity.toFixed(2)}</span>}
        </div>
      </div>
    </div>
  );
}

function CompareColumn({ res, others }: { res?: SearchResponse; others: Set<string>[] }) {
  const { open } = useDocDrawer();
  if (!res) return <div className="card h-40 animate-pulse" />;
  return (
    <div className="card overflow-hidden">
      <div className="border-b border-zinc-200 px-4 py-3 dark:border-zinc-800">
        <div className="flex items-center justify-between text-sm font-semibold"><Tip text={MODE_INFO[res.mode].tip}>{MODE_INFO[res.mode].label}</Tip><span className="text-xs font-normal tabular-nums text-zinc-500">{res.total_results} docs · {res.latency_ms} ms</span></div>
      </div>
      <ol className="divide-y divide-zinc-100 dark:divide-zinc-800">
        {res.results.map((r, i) => {
          const unique = others.every((o) => !o.has(r.document_id));
          return (
            <li key={r.document_id} className="flex items-start gap-3 px-4 py-2.5">
              <span className="mt-0.5 w-5 text-xs tabular-nums text-zinc-400">{i + 1}</span>
              <button onClick={() => open(r.document_id, r.passage)} className="min-w-0 flex-1 text-left">
                <span className="block truncate text-sm font-medium hover:text-indigo-600" title={r.title}>{r.title}</span>
                <span className="text-xs text-zinc-500">{r.department}{unique && <span className="ml-2 rounded bg-amber-100 px-1 text-[10px] font-medium text-amber-800 dark:bg-amber-500/20 dark:text-amber-300">only here</span>}</span>
              </button>
              <span className="text-xs tabular-nums text-zinc-500">{scoreLabel(res.mode, r).value}</span>
            </li>
          );
        })}
        {!res.results.length && <li className="px-4 py-6 text-center text-sm text-zinc-500">No results</li>}
      </ol>
    </div>
  );
}

export default function EnterpriseSearch() {
  const { persona, current } = usePersona();
  const [params, setParams] = useSearchParams();
  const q = params.get("q") ?? "";
  const view = (params.get("mode") as View) || "hybrid";
  const filters = { department: params.get("department") ?? "", doc_type: params.get("doc_type") ?? "", source: params.get("source") ?? "" };
  const [input, setInput] = useState(q);
  const [results, setResults] = useState<Partial<Record<SearchMode, SearchResponse>>>({});
  const [error, setError] = useState<string>();
  const meta = useAsync(api.meta, []);
  const sources = useAsync(api.sources, [persona]);

  useEffect(() => setInput(q), [q]);
  const set = (patch: Record<string, string>) => {
    const next = new URLSearchParams(params);
    Object.entries(patch).forEach(([k, v]) => (v ? next.set(k, v) : next.delete(k)));
    setParams(next);
  };

  const filterKey = JSON.stringify(filters);
  useEffect(() => {
    if (!q.trim()) { setResults({}); return; }
    let cancelled = false;
    const modes = view === "compare" ? MODES : [view];
    setError(undefined);
    setResults({});
    Promise.all(modes.map((m) => api.search(q, m, filters, view === "compare" ? 8 : 15)))
      .then((rs) => !cancelled && setResults(Object.fromEntries(rs.map((r) => [r.mode, r]))))
      .catch((e) => !cancelled && setError(e.message));
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q, view, filterKey, persona]);

  const single = view !== "compare" ? results[view] : undefined;
  const docSets = useMemo(() => Object.fromEntries(MODES.map((m) => [m, new Set(results[m]?.results.map((r) => r.document_id))])) as Record<SearchMode, Set<string>>, [results]);
  const blocked = Math.max(0, ...Object.values(results).map((r) => r?.blocked_count ?? 0));
  const anyFilter = Object.values(filters).some(Boolean);

  return (
    <div className="mx-auto max-w-6xl px-4 py-5 sm:px-8 sm:py-8">
      <PageHeader title="Enterprise Search" subtitle="Search company knowledge directly — no AI-generated answer, just ranked passages you can verify." />
      <form onSubmit={(e) => { e.preventDefault(); set({ q: input.trim() }); }} className="flex gap-2">
        <div className="flex flex-1 items-center gap-2 rounded-xl border border-zinc-200 bg-white px-4 focus-within:border-indigo-300 focus-within:ring-4 focus-within:ring-indigo-500/10 dark:border-zinc-700 dark:bg-zinc-900">
          <SearchIcon className="h-4 w-4 text-zinc-400" />
          <input autoFocus value={input} onChange={(e) => setInput(e.target.value)} placeholder="Search policies, customers, products, meeting notes…" className="flex-1 bg-transparent py-3 text-sm outline-none" />
          {input && <button type="button" onClick={() => { setInput(""); set({ q: "" }); }} className="text-zinc-400 hover:text-zinc-600"><X className="h-4 w-4" /></button>}
        </div>
        <button className="btn-primary !px-5">Search</button>
      </form>

      <div className="mt-4 flex flex-wrap items-center gap-3">
        <div className="inline-flex rounded-lg border border-zinc-200 p-0.5 dark:border-zinc-700">
          {(["hybrid", "keyword", "semantic", "compare"] as View[]).map((m) => (
            <button key={m} onClick={() => set({ mode: m === "hybrid" ? "" : m })} title={MODE_INFO[m].tip}
              className={clsx("rounded-md px-3 py-1.5 text-xs font-medium transition-colors", view === m ? "bg-indigo-600 text-white" : "text-zinc-600 hover:bg-zinc-100 dark:text-zinc-300 dark:hover:bg-zinc-800")}>{MODE_INFO[m].label}</button>
          ))}
        </div>
        <Tip text={MODE_INFO[view].tip}><span className="text-xs text-zinc-500">How does {MODE_INFO[view].label.toLowerCase()} work?</span></Tip>
        <div className="ml-auto flex flex-wrap gap-2">
          <select className="input !w-44 !py-1.5 text-xs" value={filters.department} onChange={(e) => set({ department: e.target.value })}><option value="">All departments</option>{meta.data?.departments.map((d) => <option key={d}>{d}</option>)}</select>
          <select className="input !w-48 !py-1.5 text-xs" value={filters.doc_type} onChange={(e) => set({ doc_type: e.target.value })}><option value="">All document types</option>{meta.data?.doc_types.map((d) => <option key={d}>{d}</option>)}</select>
          <select className="input !w-44 !py-1.5 text-xs" value={filters.source} onChange={(e) => set({ source: e.target.value })}><option value="">All sources</option>{sources.data?.active.map((s) => <option key={s.name}>{s.name}</option>)}</select>
          {anyFilter && <button className="btn-ghost !py-1 text-xs" onClick={() => set({ department: "", doc_type: "", source: "" })}><X className="h-3 w-3" />Clear</button>}
        </div>
      </div>

      {q && (
        <div className="mt-5 flex flex-wrap items-center gap-3 text-xs text-zinc-500">
          {single && <span className="tabular-nums">{single.total_results} document{single.total_results === 1 ? "" : "s"} · {single.latency_ms} ms · searching as {current?.title}</span>}
          {single && single.terms.length > 0 && <span>terms: {single.terms.map((t) => <code key={t} className="mx-0.5 rounded bg-zinc-100 px-1 dark:bg-zinc-800">{t}</code>)}</span>}
          {blocked > 0 && <span className="chip !border-amber-300 !text-amber-700 dark:!text-amber-300"><EyeOff className="h-3 w-3" />{blocked} matching document{blocked > 1 ? "s" : ""} hidden by access control (simulated)</span>}
        </div>
      )}
      {error && <div className="mt-4 rounded-lg bg-rose-50 p-3 text-sm text-rose-700 dark:bg-rose-500/10 dark:text-rose-300">{error}</div>}

      {!q && (
        <div className="mt-10">
          <h2 className="mb-3 text-sm font-semibold">Try these to see the modes differ</h2>
          <div className="grid gap-3 sm:grid-cols-2">
            {EXAMPLES.map((e) => (
              <button key={e.q} onClick={() => set({ q: e.q, mode: "compare" })} className="card flex items-center gap-3 p-4 text-left hover:border-indigo-300">
                <FileText className="h-4 w-4 shrink-0 text-indigo-500" />
                <span><span className="block text-sm font-medium">{e.q}</span><span className="text-xs text-zinc-500">{e.why}</span></span>
              </button>
            ))}
          </div>
        </div>
      )}

      {q && view === "compare" && (
        <div className="mt-5 grid gap-4 lg:grid-cols-3">
          {MODES.map((m) => <CompareColumn key={m} res={results[m]} others={MODES.filter((o) => o !== m).map((o) => docSets[o])} />)}
        </div>
      )}

      {q && single && (
        <div className="mt-5 space-y-3">
          <p className="text-xs text-zinc-500"><Tip text={single.explanation}>Score: {scoreLabel(single.mode, single.results[0] ?? ({ score: 0 } as SearchResult)).name}</Tip></p>
          {single.results.map((r) => <ResultCard key={r.document_id} r={r} res={single} />)}
          {!single.results.length && <div className="card p-8 text-center text-sm text-zinc-500">No matching documents you can access.{anyFilter && " Try clearing the filters."}</div>}
        </div>
      )}
      {q && !single && view !== "compare" && !error && <div className="mt-5 space-y-3">{[0, 1, 2].map((i) => <div key={i} className="card h-28 animate-pulse" />)}</div>}
    </div>
  );
}
