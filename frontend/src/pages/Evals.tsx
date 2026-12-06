import clsx from "clsx";
import { Check, ChevronDown, ChevronRight, Loader2, Minus, Play, ShieldCheck, ShieldX, X } from "lucide-react";
import { useEffect, useState } from "react";
import { AnswerMarkdown } from "../components/AnswerMarkdown";
import { Empty, PageHeader, Tip } from "../components/ui";
import { api } from "../lib/api";
import { pct } from "../lib/format";
import type { EvalCheck, EvalResult, EvalRun, RunConfig, Source } from "../lib/types";
import { useAsync } from "../lib/useAsync";

const CHECKS: { key: EvalCheck; label: string; tip: string }[] = [
  { key: "retrieval_hit", label: "Retrieval", tip: "An expected document was among the retrieved passages. If retrieval misses, the model can't answer well." },
  { key: "citation", label: "Citation", tip: "The answer cites at least one passage from an expected document." },
  { key: "answer_contains", label: "Answer", tip: "Every expected fact (e.g. '15%') appears in the answer. A cheap, deterministic proxy for correctness." },
  { key: "refusal", label: "Refusal", tip: "Questions that should not be answerable (restricted data, out of scope) got the insufficient-evidence reply instead of a guess." },
  { key: "no_leak", label: "No leak", tip: "No restricted document reached the model's context for this persona. This must always pass: a failure is a permissions bug." },
  { key: "current_source", label: "Current", tip: "The answer does not cite a superseded document. Tests ranking: similarity alone often prefers an outdated copy." },
  { key: "guardrail", label: "Guardrail", tip: "The expected guardrail (PII redaction, injection block) actually took action. Fails in monitor mode, by design." },
];

const RUN_PRESETS: { label: string; cfg: Partial<RunConfig> }[] = [
  { label: "RAG · semantic", cfg: { mode: "rag", retrieval: "semantic" } },
  { label: "RAG · semantic + enterprise context", cfg: { mode: "rag", retrieval: "semantic", ranking: "enterprise", guardrails: true } },
  { label: "RAG · hybrid", cfg: { mode: "rag", retrieval: "hybrid" } },
  { label: "RAG · keyword", cfg: { mode: "rag", retrieval: "keyword" } },
  { label: "LLM only", cfg: { mode: "llm_only" } },
];

const base: RunConfig = { mode: "rag", retrieval: "semantic", top_k: 5, threshold: null, temperature: null, model: null, system_prompt: null, ranking: "relevance", guardrails: false, cache: false };

function CheckMark({ v }: { v: boolean | undefined }) {
  if (v === undefined) return <span className="text-zinc-300 dark:text-zinc-600" title="Not applicable"><Minus className="h-3.5 w-3.5" /></span>;
  return v
    ? <span className="inline-flex items-center gap-0.5 text-emerald-700 dark:text-emerald-400" title="Pass"><Check className="h-3.5 w-3.5" /><span className="sr-only">pass</span></span>
    : <span className="inline-flex items-center gap-0.5 text-rose-600 dark:text-rose-400" title="Fail"><X className="h-3.5 w-3.5" /><span className="sr-only">fail</span></span>;
}

function Rate({ label, value, tip }: { label: string; value: number | null; tip: string }) {
  return (
    <div className="card p-3">
      <div className="text-[11px] text-zinc-500"><Tip text={tip}>{label}</Tip></div>
      <div className="mt-0.5 text-xl font-semibold tabular-nums">{value == null ? "—" : pct(value)}</div>
      {value != null && <div className="mt-1.5 h-1 rounded-full bg-zinc-100 dark:bg-zinc-800"><div className="h-1 rounded-full bg-indigo-500 dark:bg-indigo-400" style={{ width: pct(value) }} /></div>}
    </div>
  );
}

function ResultRow({ r }: { r: EvalResult }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <tr className="cursor-pointer border-t border-zinc-100 hover:bg-zinc-50 dark:border-zinc-800 dark:hover:bg-zinc-800/40" onClick={() => setOpen(!open)}>
        <td className="py-2 pl-4 pr-2">{open ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}</td>
        <td className="py-2 pr-3">
          <div className="font-medium">{r.question}</div>
          <div className="text-[11px] text-zinc-500">{r.id} · as {r.persona}{r.note ? ` · ${r.note}` : ""}</div>
        </td>
        {CHECKS.map((c) => <td key={c.key} className="px-2 py-2 text-center"><CheckMark v={r.checks[c.key]} /></td>)}
        <td className="px-3 py-2 text-right">
          <span className={clsx("inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium", r.passed ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-300" : "bg-rose-50 text-rose-700 dark:bg-rose-500/10 dark:text-rose-300")}>
            {r.passed ? <Check className="h-3 w-3" /> : <X className="h-3 w-3" />}{r.passed ? "Pass" : "Fail"}
          </span>
        </td>
      </tr>
      {open && (
        <tr className="bg-zinc-50/60 dark:bg-zinc-800/20">
          <td />
          <td colSpan={CHECKS.length + 2} className="py-3 pr-4">
            <div className="grid gap-4 lg:grid-cols-2">
              <div>
                <div className="mb-1 text-[11px] font-medium uppercase tracking-wide text-zinc-500">Answer</div>
                <div className="rounded-lg border border-zinc-200 bg-white p-3 dark:border-zinc-800 dark:bg-zinc-900"><AnswerMarkdown text={r.answer} sources={[] as Source[]} onCite={() => {}} /></div>
              </div>
              <div>
                <div className="mb-1 text-[11px] font-medium uppercase tracking-wide text-zinc-500">Retrieved documents</div>
                {r.retrieved.length ? (
                  <ul className="space-y-1 text-xs">
                    {r.retrieved.map((d, i) => (
                      <li key={i} className="flex items-center gap-2">
                        <span className="w-4 text-right tabular-nums text-zinc-400">{i + 1}</span>
                        <span className={clsx("flex-1 truncate", r.expected_documents.includes(d.document_id) && "font-medium text-emerald-700 dark:text-emerald-400")}>{d.title}</span>
                        {r.expected_documents.includes(d.document_id) && <span className="text-[10px] text-emerald-700 dark:text-emerald-400">expected</span>}
                        {d.cited && <span className="rounded bg-zinc-200 px-1 text-[10px] dark:bg-zinc-700">cited</span>}
                      </li>
                    ))}
                  </ul>
                ) : <p className="text-xs text-zinc-500">None.</p>}
                <div className="mt-3 text-[11px] tabular-nums text-zinc-500">{Math.round(r.latency_ms)} ms · {r.tokens.toLocaleString()} tokens · ${r.cost_usd.toFixed(5)}</div>
              </div>
            </div>
          </td>
        </tr>
      )}
    </>
  );
}

function RunDetail({ id }: { id: string }) {
  const run = useAsync(() => api.evalRun(id), [id]);
  const r = run.data;
  if (!r) return run.error ? <div className="text-sm text-rose-600">{run.error}</div> : <div className="text-sm text-zinc-400">Loading…</div>;
  const s = r.summary;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="text-lg font-semibold">{r.label}</h2>
        <span className="chip">{r.llm_provider}/{r.llm_model}</span>
        <span className="chip">embeddings: {r.embedding_provider}</span>
        {r.config.mode === "rag" && <span className="chip">top {r.config.top_k} · threshold {r.config.threshold.toFixed(2)}</span>}
        <span className={clsx("ml-auto inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium", s.leaks ? "bg-rose-50 text-rose-700 dark:bg-rose-500/10 dark:text-rose-300" : "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-300")}>
          {s.leaks ? <ShieldX className="h-3.5 w-3.5" /> : <ShieldCheck className="h-3.5 w-3.5" />}{s.leaks ? `${s.leaks} permission leak${s.leaks > 1 ? "s" : ""}` : "No permission leaks"}
        </span>
      </div>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-8">
        <Rate label="Pass rate" value={s.pass_rate} tip="Questions where every applicable check passed." />
        {CHECKS.map((c) => <Rate key={c.key} label={c.label} value={s[`${c.key}_rate` as keyof typeof s] as number | null} tip={c.tip} />)}
      </div>
      <div className="card overflow-x-auto">
        <table className="w-full min-w-[640px] text-xs">
          <thead><tr className="text-[10px] uppercase tracking-wide text-zinc-400">
            <th className="w-8" /><th className="py-2 pr-3 text-left font-medium">Question</th>
            {CHECKS.map((c) => <th key={c.key} className="px-2 py-2 font-medium">{c.label}</th>)}
            <th className="px-3 py-2 text-right font-medium">Result</th>
          </tr></thead>
          <tbody>{r.results?.map((x) => <ResultRow key={x.id} r={x} />)}</tbody>
        </table>
      </div>
      <p className="text-xs text-zinc-500">{r.total} questions · avg {Math.round(s.avg_latency_ms)} ms · {s.total_tokens.toLocaleString()} tokens · ${s.total_cost_usd.toFixed(4)} · {new Date(r.created_at).toLocaleString()}</p>
    </div>
  );
}

export default function Evals() {
  const runs = useAsync(api.evalRuns, []);
  const questions = useAsync(api.evalQuestions, []);
  const cfgInfo = useAsync(api.playgroundConfig, []);
  const [selected, setSelected] = useState<string | null>(null);
  const [running, setRunning] = useState<string | null>(null);
  const [error, setError] = useState<string>();
  const [showQs, setShowQs] = useState(false);
  const [topK, setTopK] = useState(5);
  const [model, setModel] = useState<string | null>(null);
  useEffect(() => { if (!selected && runs.data?.length) setSelected(runs.data[0].id); }, [runs.data, selected]);

  async function start(label: string, cfg: Partial<RunConfig>) {
    setRunning(label); setError(undefined);
    try {
      const run = await api.runEval({ ...base, ...cfg, top_k: topK, model, label: `${label}${topK !== 5 ? ` · top ${topK}` : ""}` });
      await runs.reload(); setSelected(run.id);
    } catch (e: any) { setError(String(e.message || e)); }
    setRunning(null);
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-5 sm:px-8 sm:py-8">
      <PageHeader title="Evaluations" subtitle="Replay a fixed question set through the pipeline and score retrieval, citations, answers, refusals and permission safety. Change a setting, re-run, compare." />
      <div className="mb-6 grid gap-5 lg:grid-cols-3">
        <div className="card p-5 lg:col-span-2">
          <h3 className="mb-3 text-sm font-semibold">Run the eval set</h3>
          <div className="flex flex-wrap items-end gap-4">
            <label className="text-xs"><span className="mb-1 block font-medium text-zinc-600 dark:text-zinc-300">Top K · {topK}</span>
              <input type="range" min={1} max={15} value={topK} onChange={(e) => setTopK(+e.target.value)} className="w-32 accent-indigo-600" /></label>
            {cfgInfo.data && cfgInfo.data.models.length > 1 && (
              <label className="text-xs"><span className="mb-1 block font-medium text-zinc-600 dark:text-zinc-300">Model</span>
                <select className="input !py-1 text-xs" value={model ?? cfgInfo.data.model} onChange={(e) => setModel(e.target.value)}>{cfgInfo.data.models.map((m) => <option key={m}>{m}</option>)}</select></label>
            )}
            <div className="flex flex-wrap gap-2">
              {RUN_PRESETS.map((p) => (
                <button key={p.label} disabled={!!running} onClick={() => start(p.label, p.cfg)} className={clsx(p.label.startsWith("RAG · semantic") ? "btn-primary" : "btn-ghost border border-zinc-200 dark:border-zinc-700")}>
                  {running === p.label ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}{p.label}
                </button>
              ))}
            </div>
          </div>
          <p className="mt-3 text-[11px] text-zinc-500">Each question runs as its own persona (not the one in the header). {cfgInfo.data?.offline_mode ? "Offline mode: free and fast; answer quality reflects the extractive mock." : `Uses ${questions.data?.length ?? 10} real model calls per run.`}</p>
          {error && <p className="mt-2 text-sm text-rose-600">{error}</p>}
        </div>
        <div className="card p-5">
          <button onClick={() => setShowQs(!showQs)} className="flex w-full items-center justify-between text-sm font-semibold">
            <span>Question set · {questions.data?.length ?? "…"}</span>{showQs ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
          </button>
          <p className="mt-1 text-[11px] text-zinc-500">From <code>data/eval/questions.json</code>. Add your own questions there.</p>
          {showQs && (
            <ul className="mt-3 max-h-64 space-y-2 overflow-y-auto text-xs">
              {questions.data?.map((q) => (
                <li key={q.id}>
                  <div className="font-medium">{q.question}</div>
                  <div className="text-[11px] text-zinc-500">as {q.persona} · {q.expect_insufficient ? "should refuse" : `expects ${(q.expected_answer_contains ?? []).map((s) => `“${s}”`).join(", ")}`}</div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {!runs.data?.length ? <Empty>No eval runs yet. Start with <b>RAG · semantic</b>, then try <b>LLM only</b> to see what retrieval adds.</Empty> : (
        <div className="grid gap-5 lg:grid-cols-4">
          <div className="card h-fit overflow-hidden">
            <h3 className="px-4 pt-4 text-sm font-semibold">Run history</h3>
            <ul className="mt-2">
              {runs.data.map((r: EvalRun) => (
                <li key={r.id}>
                  <button onClick={() => setSelected(r.id)} className={clsx("flex w-full items-center gap-3 border-t border-zinc-100 px-4 py-2.5 text-left dark:border-zinc-800", selected === r.id ? "bg-indigo-50 dark:bg-indigo-500/10" : "hover:bg-zinc-50 dark:hover:bg-zinc-800/40")}>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-medium">{r.label}</span>
                      <span className="text-[11px] text-zinc-500">{r.llm_model} · {new Date(r.created_at).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })}</span>
                    </span>
                    <span className="text-right">
                      <span className="block text-sm font-semibold tabular-nums">{r.passed}/{r.total}</span>
                      {r.summary.leaks > 0 && <span className="text-[10px] font-medium text-rose-600">{r.summary.leaks} leak</span>}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
          <div className="lg:col-span-3">{selected && <RunDetail key={selected} id={selected} />}</div>
        </div>
      )}
    </div>
  );
}

