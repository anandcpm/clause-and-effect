export interface Persona {
  id: string; name: string; title: string; avatar: string;
  departments: string[]; can_view_confidential: boolean; description: string;
  /** Set for Legal Counsel: the one client whose matter files this persona may read. */
  client: string;
}

export interface DocumentMeta {
  id: string; title: string; filename: string; file_type: string; department: string;
  doc_type: string; source: string; sensitivity: "company" | "department" | "confidential" | "privileged"; client?: string;
  author?: string; doc_date?: string; customers: string[]; products: string[];
  summary?: string; status: "pending" | "processing" | "indexed" | "failed"; error?: string;
  chunk_count: number; char_count: number; is_seed: number; created_at: string;
  lifecycle?: "current" | "superseded" | "draft"; superseded_by?: string | null;
  indexed_at?: string; content?: string;
}

export interface Source {
  n: number; document_id: string; title: string; heading?: string; department: string;
  doc_type: string; source: string; sensitivity: string; chunk_index: number;
  similarity: number; excerpt: string; cited: boolean; flagged?: boolean;
}

export interface AnswerMeta {
  insufficient_evidence?: boolean; followups?: string[]; blocked_count?: number;
  llm_provider?: string; llm_model?: string;
  usage?: { prompt_tokens: number; completion_tokens: number; embedding_tokens: number; estimated: boolean };
  cost_usd?: number; retrieval_ms?: number; llm_ms?: number; total_ms?: number;
  quarantined?: number; guardrail_blocked?: boolean;
}

export interface Message {
  id: string; role: "user" | "assistant"; content: string;
  sources: Source[]; meta: AnswerMeta; streaming?: boolean; error?: string;
}

export interface Conversation { id: string; title: string; updated_at: string; }

export interface Health {
  status: string; llm_provider: string; llm_model: string; embedding_provider: string;
  embedding_model: string; offline_mode: boolean; documents: number; chunks: number;
  top_k: number; similarity_threshold: number; chunk_size: number; chunk_overlap: number;
  document_changes: boolean; budget_exhausted: boolean; environment: string;
}

export type SearchMode = "keyword" | "semantic" | "hybrid";

export interface SearchResult {
  document_id: string; chunk_id: string; chunk_index: number; title: string; heading?: string;
  department: string; doc_type: string; source: string; sensitivity: string; doc_date?: string;
  excerpt: string; passage: string; score: number; bm25: number | null; similarity: number | null;
  keyword_rank: number | null; semantic_rank: number | null; more_passages: number;
}

export interface SearchResponse {
  query: string; mode: SearchMode; terms: string[]; highlight: string[];
  results: SearchResult[]; total_results: number; blocked_count: number;
  threshold: number; explanation: string; latency_ms: number;
}

// ---- Phase 3: Playground, Observability, Evals ----------------------------------
export type PlaygroundMode = "rag" | "llm_only";
export type Retrieval = "semantic" | "keyword" | "hybrid";

export interface RunConfig {
  mode: PlaygroundMode; retrieval: Retrieval; top_k: number;
  threshold: number | null; temperature: number | null; model: string | null;
  system_prompt: string | null; ranking: Ranking; guardrails: boolean; cache: boolean;
}

export type Ranking = "relevance" | "enterprise";

export interface PlaygroundDefaults {
  llm_provider: string; embedding_provider: string; embedding_model: string; offline_mode: boolean;
  models: string[]; model: string; temperature: number; top_k: number; threshold: number;
  system_prompt_rag: string; system_prompt_llm_only: string; chunk_size: number; chunk_overlap: number;
  ranking_weights: Record<string, number>; authority: Record<string, number>; lifecycle: Record<string, number>;
}

export interface RankSignals {
  freshness: number; authority: number; engagement: number; affinity: number;
  lifecycle: "current" | "superseded" | "draft"; age_days: number;
}

export interface GuardrailCheck {
  stage: "input" | "context" | "output"; name: string; label: string; triggered: boolean;
  action: string | null; detail: string; enforced: boolean;
}

export interface AuditRecord {
  id: string; persona: string; kind: string; created_at: string; outcome: string; withheld: number;
  config: { mode: string; retrieval: string | null; ranking: string | null; guardrails: boolean; model: string; policy: string };
  documents: { id: string; title: string; sensitivity: string; cited: boolean }[];
  guardrails: { name: string; stage: string; action: string; enforced: boolean }[];
}

export interface PlaygroundSource extends Omit<Source, "similarity"> {
  similarity: number | null; bm25: number | null; rrf: number | null;
  semantic_rank: number | null; keyword_rank: number | null;
  // enterprise ranking (only when ranking = "enterprise")
  base_rank?: number; final_rank?: number; relevance?: number; enterprise_score?: number;
  signals?: RankSignals; reasons?: string[];
  // governance
  access: string; author?: string | null; doc_date?: string | null;
  lifecycle: string; superseded_by?: string | null;
}

export interface PlaygroundResult {
  question: string; persona: string; answer: string; insufficient_evidence: boolean;
  sources: PlaygroundSource[]; blocked_count: number; below_threshold: number; llm_called: boolean;
  prompt: { role: string; content: string }[];
  usage: { prompt_tokens: number; completion_tokens: number; embedding_tokens: number; estimated: boolean };
  cost_usd: number; latency: { retrieval_ms: number; llm_ms: number; total_ms: number };
  config: RunConfig & { llm_provider: string; model: string; temperature: number; threshold: number };
  blocked: boolean;
  guardrails: GuardrailCheck[];
  ranking: { mode: Ranking; pool: number; moved: number; pushed_out: { title: string; heading?: string; base_rank: number; reasons: string[] }[] } | null;
  quarantined: { title: string; heading?: string }[];
  governance: { audit_id: string; policy: string; outcome: string; withheld_by_sensitivity: Record<string, number> };
  savings: { cache_hit: boolean; llm_call_avoided: boolean; tokens_saved: number; usd_saved: number; reasons: string[] };
}

export interface ChunkPreview {
  document_id: string; title: string; chars: number; chunk_size: number; chunk_overlap: number;
  indexed_chunks: number; indexed_settings: { chunk_size: number; chunk_overlap: number };
  count: number; avg_chars: number;
  chunks: { index: number; heading: string; text: string; chars: number }[];
}

export interface MetricGroup { key: string; requests: number; cost_usd: number; tokens: number; p50_ms: number | null; }

export interface MetricsOverview {
  days: number; since: string;
  totals: {
    requests: number; prompt_tokens: number; completion_tokens: number; embedding_tokens: number;
    cost_usd: number; avg_cost_usd: number; p50_ms: number | null; p95_ms: number | null;
    avg_retrieval_ms: number | null; avg_llm_ms: number | null; insufficient_rate: number;
    blocked_rate: number; avg_top_similarity: number | null; estimated_share: number;
  };
  feedback: { up: number; down: number };
  by_day: { date: string; requests: number; cost_usd: number; tokens: number; p50_ms: number | null; p95_ms: number | null }[];
  by_kind: MetricGroup[]; by_persona: MetricGroup[]; by_model: MetricGroup[];
  recent: {
    created_at: string; kind: string; persona: string; llm_provider: string; llm_model: string;
    retrieval_mode: string | null; prompt_tokens: number; completion_tokens: number;
    embedding_tokens: number; tokens_estimated: number; cost_usd: number; retrieval_ms: number;
    llm_ms: number; total_ms: number; chunks_retrieved: number; chunks_blocked: number;
    top_similarity: number | null; insufficient_evidence: number;
  }[];
}

export interface EvalQuestion {
  id: string; persona: string; question: string; expected_answer_contains?: string[];
  expected_documents?: string[]; forbidden_documents?: string[]; expect_insufficient?: boolean; note?: string;
  superseded_documents?: string[]; expect_guardrails?: string[];
}

export type EvalCheck = "retrieval_hit" | "citation" | "answer_contains" | "refusal" | "no_leak" | "current_source" | "guardrail";

export interface EvalSummary {
  pass_rate: number; retrieval_hit_rate: number | null; citation_rate: number | null;
  answer_contains_rate: number | null; refusal_rate: number | null; no_leak_rate: number | null;
  current_source_rate: number | null; guardrail_rate: number | null;
  leaks: number; avg_latency_ms: number; total_cost_usd: number; total_tokens: number;
}

export interface EvalResult {
  id: string; persona: string; question: string; note?: string; answer: string;
  checks: Partial<Record<EvalCheck, boolean>>; passed: boolean; insufficient_evidence: boolean;
  retrieved: { document_id: string; title: string; cited: boolean }[]; expected_documents: string[];
  latency_ms: number; cost_usd: number; tokens: number;
}

export interface EvalRun {
  id: string; label: string; config: PlaygroundResult["config"]; llm_provider: string; llm_model: string;
  embedding_provider: string; total: number; passed: number; summary: EvalSummary; created_at: string;
  results?: EvalResult[];
}
