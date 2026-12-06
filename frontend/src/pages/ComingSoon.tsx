import { Construction } from "lucide-react";
import { PageHeader, PhaseBadge } from "../components/ui";
import { api } from "../lib/api";
import { useAsync } from "../lib/useAsync";

const PAGES = {
  search: {
    title: "Enterprise Search", phase: 2,
    what: "Search company knowledge directly — without generating an answer — using keyword (BM25), semantic (vector) and hybrid ranking, filtered by department, document type and source.",
    bullets: ["Keyword vs semantic vs hybrid results side by side", "Highlighted excerpts with source metadata", "Same backend permission filter as the assistant"],
  },
  playground: {
    title: "AI Playground — Learning Mode", phase: 3,
    what: "See what happens behind the scenes: compare LLM-only and RAG answers, tune chunking, Top-K, thresholds and prompts, and inspect retrieved chunks, scores, tokens, cost and latency.",
    bullets: ["LLM-only vs LLM + RAG comparison", "Keyword vs semantic retrieval comparison", "Every knob: model, temperature, chunk size/overlap, Top-K, threshold, system prompt", "Beginner-friendly tooltips explaining each concept"],
  },
  admin: {
    title: "Admin & Observability", phase: 3,
    what: "Dashboards for request volume, latency, token usage, cost, retrieval quality, user feedback and insufficient-evidence questions, plus an evaluation suite.",
    bullets: ["Every chat request is already being logged (preview below)", "Evaluation dataset with deterministic checks", "Retrieval relevance, citation accuracy, groundedness, permission enforcement"],
  },
} as const;

export default function ComingSoon({ page }: { page: keyof typeof PAGES }) {
  const p = PAGES[page];
  const metrics = useAsync(api.metrics, []);
  return (
    <div className="mx-auto max-w-3xl px-8 py-8">
      <PageHeader title={p.title} right={<span className="chip"><Construction className="h-3 w-3" />Planned · Phase {p.phase} <PhaseBadge phase={p.phase} /></span>} />
      <div className="card p-6">
        <p className="text-sm leading-relaxed text-zinc-600 dark:text-zinc-300">{p.what}</p>
        <ul className="mt-4 space-y-1.5 text-sm">{p.bullets.map((b) => <li key={b} className="flex gap-2"><span className="text-indigo-500">•</span>{b}</li>)}</ul>
      </div>
      {page === "admin" && metrics.data && (
        <div className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[["AI requests", metrics.data.n ?? 0], ["Avg latency", `${Math.round(Number(metrics.data.avg_ms ?? 0))} ms`], ["Tokens", metrics.data.tokens ?? 0], ["Insufficient evidence", metrics.data.insufficient ?? 0]].map(([l, v]) => (
            <div key={l as string} className="card p-4"><div className="text-xs text-zinc-500">{l}</div><div className="mt-1 text-xl font-semibold tabular-nums">{v as any}</div></div>
          ))}
        </div>
      )}
    </div>
  );
}
