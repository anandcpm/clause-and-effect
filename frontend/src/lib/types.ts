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
