import clsx from "clsx";
import { Activity, AlertTriangle, Coins, Gauge, Lock, ScrollText, ThumbsDown, ThumbsUp, Timer } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Empty, PageHeader, Tip } from "../components/ui";
import { api } from "../lib/api";
import { pct } from "../lib/format";
import { usePersona } from "../lib/persona";
import type { MetricGroup, MetricsOverview } from "../lib/types";
import { useAsync } from "../lib/useAsync";

const usd = (x: number) => (x === 0 ? "$0" : x < 0.01 ? `$${x.toFixed(4)}` : `$${x.toFixed(2)}`);
const ms = (x: number | null | undefined) => (x == null ? "—" : x >= 1000 ? `${(x / 1000).toFixed(1)} s` : `${Math.round(x)} ms`);
const KIND_LABEL: Record<string, string> = { chat: "Assistant", playground: "Playground", eval: "Evals" };

function Kpi({ icon: Icon, label, value, sub, tip }: { icon: typeof Activity; label: string; value: ReactNode; sub?: ReactNode; tip: string }) {
  return (
    <div className="card p-4">
      <div className="flex items-center gap-1.5 text-xs text-zinc-500"><Icon className="h-3.5 w-3.5" /><Tip text={tip}>{label}</Tip></div>
      <div className="mt-1 text-2xl font-semibold tabular-nums">{value}</div>
      {sub && <div className="mt-0.5 text-xs text-zinc-500">{sub}</div>}
    </div>
  );
}

/** Single-series daily bar chart. The title names the series, so no legend is needed. */
function DailyBars({ title, data, value, fmt, empty = "No data in this range" }: { title: string; data: MetricsOverview["by_day"]; value: (d: MetricsOverview["by_day"][number]) => number; fmt: (x: number) => string; empty?: string }) {
  const [hover, setHover] = useState<number | null>(null);
  const max = Math.max(...data.map(value), 0);
  const W = 560, H = 150, pad = 0, bw = (W - pad) / data.length;
  const peak = data.reduce((best, d, i) => (value(d) > value(data[best]) ? i : best), 0);
  const label = (date: string) => new Date(date + "T12:00:00").toLocaleDateString(undefined, { month: "short", day: "numeric" });
  const every = Math.ceil(data.length / 7);
  return (
    <div className="card p-5">
      <div className="mb-3 flex items-baseline justify-between">
        <h3 className="text-sm font-semibold">{title}</h3>
        <span className="text-xs tabular-nums text-zinc-500">{hover != null ? `${label(data[hover].date)}: ${fmt(value(data[hover]))}` : `Peak ${fmt(max)}`}</span>
      </div>
      {max === 0 ? <div className="grid h-[150px] place-items-center text-xs text-zinc-400">{empty}</div> : (
        <svg viewBox={`0 0 ${W} ${H + 18}`} className="w-full" role="img" aria-label={`${title} per day`}>
          <line x1={pad} x2={W} y1={H} y2={H} className="stroke-zinc-200 dark:stroke-zinc-700" />
          {data.map((d, i) => {
            const h = max ? Math.max(value(d) ? 3 : 0, (value(d) / max) * (H - 18)) : 0;
            const x = pad + i * bw + bw * 0.18, w = bw * 0.64;
            return (
              <g key={d.date} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}>
                <rect x={pad + i * bw} y={0} width={bw} height={H} fill="transparent" />
                {h > 0 && <path d={`M${x},${H} v${-(h - 4)} q0,-4 4,-4 h${w - 8} q4,0 4,4 v${h - 4} z`}
                  className={clsx(hover === i ? "fill-indigo-700 dark:fill-indigo-300" : "fill-indigo-500 dark:fill-indigo-400")} />}
                {i === peak && hover == null && h > 0 && <text x={x + w / 2} y={H - h - 4} textAnchor="middle" className="fill-zinc-600 text-[10px] dark:fill-zinc-300">{fmt(value(d))}</text>}
                {i % every === 0 && <text x={pad + i * bw + bw / 2} y={H + 14} textAnchor="middle" className="fill-zinc-400 text-[10px]">{label(d.date)}</text>}
              </g>
            );
          })}
        </svg>
      )}
    </div>
  );
}

function Breakdown({ title, rows, labels = {} }: { title: string; rows: MetricGroup[]; labels?: Record<string, string> }) {
  const max = Math.max(...rows.map((r) => r.requests), 1);
  return (
    <div className="card p-5">
      <h3 className="mb-3 text-sm font-semibold">{title}</h3>
      {!rows.length ? <p className="text-xs text-zinc-400">No requests yet.</p> : (
        <div className="overflow-x-auto"><table className="w-full text-xs">
          <thead><tr className="text-left text-[10px] uppercase tracking-wide text-zinc-400"><th className="pb-1.5 font-medium">Name</th><th className="pb-1.5 font-medium">Requests</th><th className="pb-1.5 text-right font-medium">Cost</th><th className="pb-1.5 text-right font-medium">p50</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.key} className="border-t border-zinc-100 dark:border-zinc-800" title={`${r.tokens.toLocaleString()} tokens`}>
                <td className="py-1.5 pr-2">{labels[r.key] ?? r.key}</td>
                <td className="w-2/5 py-1.5 pr-2">
                  <span className="flex items-center gap-2">
                    <span className="h-1.5 rounded-full bg-indigo-500 dark:bg-indigo-400" style={{ width: `${(r.requests / max) * 100}%` }} />
                    <span className="tabular-nums text-zinc-600 dark:text-zinc-300">{r.requests}</span>
                  </span>
                </td>
                <td className="py-1.5 text-right tabular-nums">{usd(r.cost_usd)}</td>
                <td className="py-1.5 text-right tabular-nums">{ms(r.p50_ms)}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
      )}
    </div>
  );
}

const OUTCOME: Record<string, string> = {
  answered: "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-300",
  insufficient_evidence: "bg-amber-50 text-amber-800 dark:bg-amber-500/10 dark:text-amber-300",
  blocked: "bg-rose-50 text-rose-700 dark:bg-rose-500/10 dark:text-rose-300",
};

function AuditTrail() {
  const { persona } = usePersona();
  const a = useAsync(() => api.audit(60), [persona]);
  const recs = a.data?.records ?? [];
  return (
    <div className="card overflow-hidden">
      <div className="flex flex-wrap items-end justify-between gap-2 px-5 pt-5">
        <div>
          <h3 className="flex items-center gap-1.5 text-sm font-semibold"><ScrollText className="h-4 w-4 text-zinc-400" /><Tip text="Governance: one metadata-only record per AI request: which documents shaped the answer, how many were withheld by access control, and what guardrails did. Never the question or answer text.">Audit trail</Tip></h3>
          <p className="mt-0.5 text-xs text-zinc-500">{a.data?.scope === "all" ? "Executive view: every persona's records (a stand-in for an auditor role)." : "Your own records only. Switch to the Executive persona to see everyone's."}</p>
        </div>
      </div>
      {recs.length === 0 ? <p className="px-5 py-6 text-sm text-zinc-400">No audit records yet.</p> : (
        <div className="max-h-96 overflow-auto">
          <table className="mt-3 w-full text-xs">
            <thead className="sticky top-0 bg-white dark:bg-zinc-900"><tr className="text-left text-[10px] uppercase tracking-wide text-zinc-400">
              {["Time", "Persona", "Source", "Pipeline", "Documents used", "Withheld", "Guardrail actions", "Outcome"].map((h) => <th key={h} className="px-3 py-2 font-medium first:pl-5">{h}</th>)}
            </tr></thead>
            <tbody>
              {recs.map((r) => (
                <tr key={r.id} className="border-t border-zinc-100 align-top dark:border-zinc-800">
                  <td className="whitespace-nowrap px-3 py-1.5 pl-5 tabular-nums text-zinc-500" title={r.id}>{new Date(r.created_at).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })}</td>
                  <td className="px-3 py-1.5">{r.persona}</td>
                  <td className="px-3 py-1.5">{KIND_LABEL[r.kind] ?? r.kind}</td>
                  <td className="px-3 py-1.5 text-zinc-500">{r.config.mode === "rag" ? `${r.config.ranking === "enterprise" ? "enterprise" : "relevance"} · ${r.config.guardrails ? "enforce" : "monitor"}` : "LLM only"}</td>
                  <td className="max-w-xs px-3 py-1.5">
                    {r.documents.length ? r.documents.map((d) => (
                      <div key={d.id} className="flex items-center gap-1 truncate" title={`${d.title} (${d.sensitivity})`}>
                        <span className={clsx("h-1.5 w-1.5 shrink-0 rounded-full", d.cited ? "bg-indigo-500" : "bg-zinc-300 dark:bg-zinc-600")} title={d.cited ? "cited" : "in context, not cited"} />
                        <span className="truncate">{d.title}</span>
                      </div>
                    )) : <span className="text-zinc-400">none</span>}
                  </td>
                  <td className="px-3 py-1.5 tabular-nums">{r.withheld ? <span className="flex items-center gap-1"><Lock className="h-3 w-3 text-zinc-400" />{r.withheld}</span> : <span className="text-zinc-400">0</span>}</td>
                  <td className="px-3 py-1.5">
                    <div className="flex flex-wrap gap-1">
                      {r.guardrails.length ? r.guardrails.map((g, i) => <span key={i} className={clsx("rounded px-1.5 py-0.5 text-[10px]", g.enforced ? "bg-indigo-50 text-indigo-700 dark:bg-indigo-500/15 dark:text-indigo-300" : "bg-zinc-100 text-zinc-500 dark:bg-zinc-800")}>{g.name}: {g.action}</span>) : <span className="text-zinc-400">none</span>}
                    </div>
                  </td>
                  <td className="px-3 py-1.5"><span className={clsx("whitespace-nowrap rounded-full px-2 py-0.5 text-[10px] font-medium", OUTCOME[r.outcome])}>{r.outcome.replace("_", " ")}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="px-5 py-3 text-[11px] text-zinc-400">Dot: <span className="inline-block h-1.5 w-1.5 rounded-full bg-indigo-500" /> cited in the answer, <span className="inline-block h-1.5 w-1.5 rounded-full bg-zinc-300 dark:bg-zinc-600" /> in context only. Policy: {recs[0]?.config.policy ?? "—"}.</p>
    </div>
  );
}

export default function Observability() {
  const [days, setDays] = useState(7);
  const m = useAsync(() => api.metricsOverview(days), [days]);
  const d = m.data;
  const t = d?.totals;
  const split = t && (t.avg_retrieval_ms ?? 0) + (t.avg_llm_ms ?? 0);
  return (
    <div className="mx-auto max-w-7xl px-4 py-5 sm:px-8 sm:py-8">
      <PageHeader title="Observability" subtitle="Every Assistant, Playground and Eval request logs tokens, cost, latency and retrieval stats, plus a governance audit record. No questions, answers or document text are stored."
        right={
          <div className="flex rounded-lg border border-zinc-200 p-0.5 dark:border-zinc-700">
            {[1, 7, 30].map((n) => <button key={n} onClick={() => setDays(n)} className={clsx("rounded-md px-3 py-1 text-sm", days === n ? "bg-indigo-600 text-white" : "text-zinc-600 hover:bg-zinc-100 dark:text-zinc-300 dark:hover:bg-zinc-800")}>{n === 1 ? "Today" : `${n} days`}</button>)}
          </div>
        } />
      {m.error && <div className="text-sm text-rose-600">{m.error}</div>}
      {d && t && (t.requests === 0 ? <Empty>No AI requests in this range yet. Ask the Assistant a question, or run the Playground or an eval.</Empty> : (
        <div className="space-y-5">
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-6">
            <Kpi icon={Activity} label="Requests" value={t.requests.toLocaleString()} tip="AI requests from the Assistant, Playground and Evals in this range." />
            <Kpi icon={Coins} label="Cost" value={usd(t.cost_usd)} sub={`${usd(t.avg_cost_usd)} per request`} tip="Estimated from token counts and the list prices in backend/app/observability/pricing.py. Offline mode is free." />
            <Kpi icon={Timer} label="Latency p50 / p95" value={ms(t.p50_ms)} sub={`p95 ${ms(t.p95_ms)}`} tip="End-to-end time. p50 is the typical request; p95 is the slow tail that 1 in 20 requests exceeds." />
            <Kpi icon={Gauge} label="Tokens" value={(t.prompt_tokens + t.completion_tokens).toLocaleString()} sub={`${t.prompt_tokens.toLocaleString()} in · ${t.completion_tokens.toLocaleString()} out${t.estimated_share > 0 ? " · some ≈" : ""}`} tip="Prompt (input) tokens dominate in RAG because the retrieved context is sent with every question. ≈ means estimated (~4 chars per token) when the provider gave no counts." />
            <Kpi icon={AlertTriangle} label="Insufficient evidence" value={pct(t.insufficient_rate)} tip="Share of requests answered with 'not enough information'. A spike can mean missing documents, a threshold set too high, or users asking out-of-scope questions." />
            <Kpi icon={Lock} label="Hit access control" value={pct(t.blocked_rate)} tip="Share of requests where relevant passages were withheld because of the persona's permissions (simulated)." />
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <DailyBars title="Requests per day" data={d.by_day} value={(x) => x.requests} fmt={(x) => String(Math.round(x))} />
            <DailyBars title="Cost per day" data={d.by_day} value={(x) => x.cost_usd} fmt={usd} empty={t.requests ? "No cost recorded: offline mode is free" : undefined} />
          </div>

          <div className="grid gap-5 lg:grid-cols-3">
            <div className="card p-5">
              <h3 className="mb-3 text-sm font-semibold"><Tip text="Average time spent finding passages (embedding + vector/keyword search) versus generating the answer. The LLM usually dominates.">Where the time goes</Tip></h3>
              <div className="flex h-3 gap-0.5 overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
                <div className="rounded-full bg-indigo-300 dark:bg-indigo-700" style={{ width: `${split ? ((t.avg_retrieval_ms ?? 0) / split) * 100 : 0}%` }} />
                <div className="rounded-full bg-indigo-600 dark:bg-indigo-400" style={{ width: `${split ? ((t.avg_llm_ms ?? 0) / split) * 100 : 0}%` }} />
              </div>
              <div className="mt-3 space-y-1.5 text-xs">
                <div className="flex justify-between"><span className="flex items-center gap-2"><span className="h-2 w-2 rounded-full bg-indigo-300 dark:bg-indigo-700" />Retrieval (avg)</span><span className="tabular-nums">{ms(t.avg_retrieval_ms)}</span></div>
                <div className="flex justify-between"><span className="flex items-center gap-2"><span className="h-2 w-2 rounded-full bg-indigo-600 dark:bg-indigo-400" />LLM (avg)</span><span className="tabular-nums">{ms(t.avg_llm_ms)}</span></div>
              </div>
              <div className="mt-5 grid grid-cols-2 gap-3 border-t border-zinc-100 pt-4 text-xs dark:border-zinc-800">
                <div><div className="text-zinc-500"><Tip text="Average cosine similarity of the best retrieved passage. Low values mean questions are poorly matched by the indexed documents.">Avg top similarity</Tip></div><div className="mt-0.5 text-lg font-semibold tabular-nums">{t.avg_top_similarity?.toFixed(2) ?? "—"}</div></div>
                <div><div className="text-zinc-500">User feedback</div><div className="mt-0.5 flex items-center gap-3 text-lg font-semibold tabular-nums"><span className="flex items-center gap-1"><ThumbsUp className="h-4 w-4 text-zinc-400" />{d.feedback.up}</span><span className="flex items-center gap-1"><ThumbsDown className="h-4 w-4 text-zinc-400" />{d.feedback.down}</span></div></div>
              </div>
            </div>
            <Breakdown title="By source" rows={d.by_kind} labels={KIND_LABEL} />
            <Breakdown title="By model" rows={d.by_model} />
          </div>

          <div className="grid gap-5 lg:grid-cols-3">
            <Breakdown title="By persona" rows={d.by_persona} />
            <div className="card overflow-hidden lg:col-span-2">
              <h3 className="px-5 pt-5 text-sm font-semibold">Recent requests</h3>
              <div className="max-h-96 overflow-auto">
                <table className="mt-3 w-full text-xs">
                  <thead className="sticky top-0 bg-white dark:bg-zinc-900"><tr className="text-left text-[10px] uppercase tracking-wide text-zinc-400">
                    {["Time", "Source", "Persona", "Model", "Retrieval", "Chunks", "Tokens", "Cost", "Latency", ""].map((h) => <th key={h} className="px-3 py-2 font-medium first:pl-5">{h}</th>)}
                  </tr></thead>
                  <tbody>
                    {d.recent.map((r, i) => (
                      <tr key={i} className="border-t border-zinc-100 dark:border-zinc-800">
                        <td className="whitespace-nowrap px-3 py-1.5 pl-5 tabular-nums text-zinc-500">{new Date(r.created_at).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })}</td>
                        <td className="px-3 py-1.5">{KIND_LABEL[r.kind] ?? r.kind}</td>
                        <td className="px-3 py-1.5">{r.persona}</td>
                        <td className="px-3 py-1.5">{r.llm_model}</td>
                        <td className="px-3 py-1.5">{r.retrieval_mode ?? "—"}</td>
                        <td className="px-3 py-1.5 tabular-nums">{r.chunks_retrieved}{r.chunks_blocked > 0 && <span className="ml-1 text-zinc-400" title="withheld by access control">(+{r.chunks_blocked} <Lock className="inline h-2.5 w-2.5" />)</span>}</td>
                        <td className="px-3 py-1.5 tabular-nums">{r.tokens_estimated ? "≈" : ""}{(r.prompt_tokens + r.completion_tokens).toLocaleString()}</td>
                        <td className="px-3 py-1.5 tabular-nums">{usd(r.cost_usd ?? 0)}</td>
                        <td className="px-3 py-1.5 tabular-nums">{ms(r.total_ms)}</td>
                        <td className="px-3 py-1.5">{!!r.insufficient_evidence && <span className="flex items-center gap-1 text-amber-700 dark:text-amber-300" title="Insufficient evidence"><AlertTriangle className="h-3 w-3" />refused</span>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
          <AuditTrail />
        </div>
      ))}
    </div>
  );
}
