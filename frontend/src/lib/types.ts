export interface Persona {
  id: string; name: string; title: string; avatar: string;
  departments: string[]; can_view_confidential: boolean; description: string;
}

export interface DocumentMeta {
  id: string; title: string; filename: string; file_type: string; department: string;
  doc_type: string; source: string; sensitivity: "company" | "department" | "confidential";
  author?: string; doc_date?: string; customers: string[]; products: string[];
  summary?: string; status: "pending" | "processing" | "indexed" | "failed"; error?: string;
  chunk_count: number; char_count: number; is_seed: number; created_at: string;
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
