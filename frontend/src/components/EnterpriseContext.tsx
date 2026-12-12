/** Enterprise context layer views for the Playground: pipeline trace, guardrails, ranking signals. */
import clsx from "clsx";
import { AlertTriangle, ArrowDown, ArrowUp, Ban, Check, FileClock, Lock, Minus, ShieldCheck, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import type { GuardrailCheck, Persona, PlaygroundResult, PlaygroundSource } from "../lib/types";

type Tone = "pass" | "acted" | "warn" | "block" | "off";

const TONE: Record<Tone, { icon: LucideIcon; cls: string; label: string }> = {
  pass: { icon: Check, cls: "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300", label: "pass" },
  acted: { icon: ShieldCheck, cls: "bg-indigo-100 text-indigo-700 dark:bg-indigo-500/20 dark:text-indigo-300", label: "acted" },
  warn: { icon: AlertTriangle, cls: "bg-amber-100 text-amber-800 dark:bg-amber-500/15 dark:text-amber-300", label: "warning" },
  block: { icon: Ban, cls: "bg-rose-100 text-rose-700 dark:bg-rose-500/15 dark:text-rose-300", label: "blocked" },
  off: { icon: Minus, cls: "bg-zinc-100 text-zinc-500 dark:bg-zinc-800 dark:text-zinc-400", label: "off" },
};

function toneOf(checks: GuardrailCheck[]): Tone {
  const hit = checks.filter((c) => c.triggered);
  if (!hit.length) return "pass";
  if (hit.some((c) => c.enforced && c.action === "blocked")) return "block";
  if (hit.some((c) => !c.enforced || c.action === "warned")) return "warn";
  return "acted";
}

function summary(checks: GuardrailCheck[], fallback: string) {
  const hit = checks.filter((c) => c.triggered);
  return hit.length ? hit.map((c) => `${c.label}: ${c.action}`).join(" · ") : fallback;
}

function StageIcon({ tone }: { tone: Tone }) {
  const t = TONE[tone];
  return <span className={clsx("relative z-10 grid h-5 w-5 shrink-0 place-items-center rounded-full", t.cls)} title={t.label}><t.icon className="h-3 w-3" /><span className="sr-only">{t.label}</span></span>;
}

/** The eight stages every run goes through, with what each one did for this question. */
export function PipelineTrace({ r, persona }: { r: PlaygroundResult; persona?: Persona }) {
  const g = r.guardrails;
  const rag = r.config.mode === "rag";
  const input = g.filter((c) => c.stage === "input");
  const context = g.filter((c) => c.stage === "context");
  const output = g.filter((c) => c.stage === "output");
  const guardTone = (c: GuardrailCheck[]) => (r.config.guardrails || c.some((x) => x.triggered) ? toneOf(c) : "off");
  const skipped = r.blocked || !rag;
  const stages: { name: string; tone: Tone; detail: ReactNode }[] = [
    { name: "Identity", tone: "pass", detail: persona ? `${persona.title} · ${persona.client ? `${persona.client} matter files only` : persona.can_view_confidential ? "all departments + confidential" : `${persona.departments.length} departments`}` : r.persona },
    { name: "Input guardrails", tone: guardTone(input), detail: summary(input, r.config.guardrails ? "No PII or injection found" : "Monitor only: nothing found") },
    { name: "Permission-aware retrieval", tone: skipped ? "off" : r.blocked_count ? "acted" : "pass",
      detail: !rag ? "LLM only: no retrieval" : r.blocked ? "Skipped: request blocked" : `${r.sources.length + r.quarantined.length} permitted passage${r.sources.length + r.quarantined.length === 1 ? "" : "s"}${r.blocked_count ? ` · ${r.blocked_count} restricted withheld` : " · nothing restricted matched"}` },
    { name: "Ranking", tone: skipped ? "off" : r.config.ranking === "enterprise" ? "acted" : "off",
      detail: skipped ? "—" : r.config.ranking === "enterprise" && r.ranking ? !r.ranking.pool ? "Enterprise signals: no permitted candidates to rank" : `Enterprise signals over ${r.ranking.pool} candidates · ${r.ranking.moved} moved · ${r.ranking.pushed_out.length} left out` : `Relevance only (${r.config.retrieval} score)` },
    { name: "Context guardrail", tone: skipped ? "off" : guardTone(context), detail: skipped ? "—" : summary(context, "No embedded instructions") },
    { name: "Generation", tone: r.llm_called ? "pass" : "off", detail: r.llm_called ? `${r.config.model} · ${r.usage.prompt_tokens.toLocaleString()} tokens in` : r.blocked ? "Not called: blocked" : "Not called: no usable evidence" },
    { name: "Output guardrails", tone: r.blocked ? "off" : guardTone(output), detail: r.blocked ? "—" : summary(output, "Clean") },
    { name: "Audit record", tone: "pass", detail: <>Logged as <code className="text-[10px]">{r.governance.audit_id}</code> · outcome {r.governance.outcome.replace("_", " ")}</> },
  ];
  return (
    <ol className="relative space-y-1.5 before:absolute before:bottom-2 before:left-[9px] before:top-2 before:w-px before:bg-zinc-200 dark:before:bg-zinc-700">
      {stages.map((s) => (
        <li key={s.name} className="flex items-start gap-2.5 text-xs">
          <StageIcon tone={s.tone} />
          <span className="w-44 shrink-0 pt-0.5 font-medium">{s.name}</span>
          <span className="min-w-0 flex-1 pt-0.5 text-zinc-500">{s.detail}</span>
        </li>
      ))}
    </ol>
  );
}

export function GuardrailList({ checks }: { checks: GuardrailCheck[] }) {
  return (
    <ul className="divide-y divide-zinc-100 rounded-lg border border-zinc-200 dark:divide-zinc-800 dark:border-zinc-800">
      {checks.map((c, i) => {
        const tone: Tone = !c.triggered ? "pass" : c.enforced && c.action === "blocked" ? "block" : !c.enforced || c.action === "warned" ? "warn" : "acted";
        return (
          <li key={i} className="flex items-start gap-2 px-3 py-1.5 text-xs">
            <StageIcon tone={tone} />
            <span className="w-14 shrink-0 pt-0.5 text-[10px] uppercase tracking-wide text-zinc-400">{c.stage}</span>
            <span className="min-w-0 flex-1 pt-0.5"><span className="font-medium">{c.label}</span><span className="text-zinc-500"> · {c.detail}</span></span>
            {c.action && <span className={clsx("shrink-0 rounded px-1.5 py-0.5 text-[10px] font-medium", TONE[tone].cls)}>{c.action}</span>}
          </li>
        );
      })}
    </ul>
  );
}

export function RankMove({ s }: { s: PlaygroundSource }) {
  if (!s.base_rank) return null;
  const d = s.base_rank - s.n;
  if (d === 0) return <span className="text-[10px] text-zinc-400" title="Same position as relevance-only ranking">= #{s.base_rank}</span>;
  return (
    <span className={clsx("flex items-center text-[10px] font-medium", d > 0 ? "text-emerald-700 dark:text-emerald-400" : "text-zinc-500")} title={`Rank by relevance alone: #${s.base_rank}`}>
      {d > 0 ? <ArrowUp className="h-3 w-3" /> : <ArrowDown className="h-3 w-3" />}from #{s.base_rank}
    </span>
  );
}

export function LifecycleBadge({ value }: { value?: string | null }) {
  if (!value || value === "current") return null;
  return <span className="inline-flex shrink-0 items-center gap-0.5 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-medium text-amber-800 dark:bg-amber-500/20 dark:text-amber-200" title="Document lifecycle from its metadata"><FileClock className="h-3 w-3" />{value}</span>;
}

const SIGNALS: [keyof Pick<NonNullable<PlaygroundSource["signals"]>, "freshness" | "authority" | "engagement" | "affinity">, string, string][] = [
  ["freshness", "Freshness", "Decays by half every 180 days of age, measured against the newest document."],
  ["authority", "Authority", "How canonical the document type is: policies and product docs are the source of truth, meeting notes are talk about it."],
  ["engagement", "Engagement", "How often employees open the document (Knowledge Hub views), log-scaled."],
  ["affinity", "Team affinity", "1 if the document is from your home team, 0.5 for another team you belong to."],
];

/** Signal bars + governance lineage for one source, shown when its row is expanded. */
export function SourceDetails({ s, weights }: { s: PlaygroundSource; weights?: Record<string, number> }) {
  return (
    <div className="grid gap-3 border-t border-zinc-200 px-3 py-2.5 text-[11px] dark:border-zinc-800 sm:grid-cols-2">
      <div>
        <div className="mb-1.5 font-medium uppercase tracking-wide text-zinc-400">Governance</div>
        <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 text-zinc-600 dark:text-zinc-300">
          <dt className="whitespace-nowrap text-zinc-400" title="The access rule that let this persona read the document">Access rule</dt><dd className="flex items-center gap-1"><Lock className="h-3 w-3 text-zinc-400" />{s.access}</dd>
          <dt className="text-zinc-400">Owner</dt><dd>{s.author ?? "—"}</dd>
          <dt className="text-zinc-400">Source system</dt><dd>{s.source}</dd>
          <dt className="text-zinc-400">Dated</dt><dd>{s.doc_date ?? "—"}</dd>
          <dt className="text-zinc-400">Lifecycle</dt><dd>{s.lifecycle}{s.superseded_by && <> · replaced by <i>{s.superseded_by}</i></>}</dd>
        </dl>
      </div>
      {s.signals ? (
        <div>
          <div className="mb-1.5 flex justify-between font-medium uppercase tracking-wide text-zinc-400"><span>Ranking signals</span><span className="normal-case tracking-normal">score {s.enterprise_score?.toFixed(3)}</span></div>
          <div className="space-y-1">
            <SignalBar label="Relevance" value={s.relevance ?? 0} tip="Retrieval score, normalised to the best candidate. Still the dominant term." />
            {SIGNALS.map(([k, label, tip]) => <SignalBar key={k} label={`${label}${weights ? ` ×${weights[k]}` : ""}`} value={s.signals![k]} tip={tip} />)}
          </div>
          {!!s.reasons?.length && <div className="mt-2 flex flex-wrap gap-1">{s.reasons.map((x) => <span key={x} className="rounded bg-zinc-100 px-1.5 py-0.5 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300">{x}</span>)}</div>}
        </div>
      ) : (
        <div className="text-zinc-500"><div className="mb-1.5 font-medium uppercase tracking-wide text-zinc-400">Ranking signals</div>Relevance only. Switch Ranking to <b>Enterprise signals</b> to see freshness, authority, engagement and team affinity.</div>
      )}
    </div>
  );
}

function SignalBar({ label, value, tip }: { label: string; value: number; tip: string }) {
  return (
    <div className="flex items-center gap-2" title={tip}>
      <span className="w-28 shrink-0 text-zinc-500">{label}</span>
      <span className="h-1.5 flex-1 rounded-full bg-zinc-100 dark:bg-zinc-800"><span className="block h-1.5 rounded-full bg-indigo-500 dark:bg-indigo-400" style={{ width: `${Math.round(value * 100)}%` }} /></span>
      <span className="w-8 text-right tabular-nums text-zinc-500">{value.toFixed(2)}</span>
    </div>
  );
}

/** Basic RAG vs an enterprise context layer, pillar by pillar. */
export const PILLARS: { pillar: string; plain: string; enterprise: string; here: string }[] = [
  { pillar: "Accuracy", plain: "Similarity only. An outdated copy that matches the wording best wins.", enterprise: "Ranks by relevance plus freshness, authority, lifecycle, usage and team, and drops superseded versions.", here: "app/context/ranking.py" },
  { pillar: "Cost", plain: "Sends the top K passages every time and pays again for every repeat question.", enterprise: "Sends only passages worth sending, serves repeat questions from a permission-scoped cache, and never pays for blocked requests.", here: "app/context/cache.py" },
  { pillar: "Guardrails", plain: "Whatever is retrieved or typed goes to the model; you hope the prompt holds.", enterprise: "Blocks jailbreaks, quarantines poisoned content, checks grounding and adds policy disclaimers around every call.", here: "app/context/guardrails.py" },
  { pillar: "Security", plain: "Often one shared index; filtering, if any, happens after retrieval. Personal data goes to the model provider.", enterprise: "Source permissions enforced inside retrieval, per user, and personal data redacted before anything leaves.", here: "app/permissions/policy.py" },
  { pillar: "Governance", plain: "No record of which documents shaped an answer, or why they were visible.", enterprise: "Per-answer lineage (owner, date, lifecycle, access rule) and a metadata-only audit trail.", here: "app/context/governance.py" },
];
