import type { AuditRecord, ChunkPreview, Conversation, DocumentMeta, EvalQuestion, EvalRun, Health, Message, MetricsOverview, Persona, PlaygroundDefaults, PlaygroundResult, RunConfig, SearchMode, SearchResponse } from "./types";

let currentPersona = localStorage.getItem("persona") || "executive";
export const setApiPersona = (id: string) => { currentPersona = id; };

const headers = (extra: Record<string, string> = {}) => ({ "X-Persona": currentPersona, ...extra });

async function req<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`/api${path}`, { ...init, headers: { ...headers(), ...(init.headers || {}) } });
  if (!res.ok) {
    let detail = res.statusText;
    try { detail = (await res.json()).detail ?? detail; } catch { /* not json */ }
    if (res.status === 401 && !path.startsWith("/auth/")) window.location.reload(); // signed out: show the sign-in screen
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

const post = <T>(path: string, body: unknown) =>
  req<T>(path, { method: "POST", body: JSON.stringify(body), headers: { "Content-Type": "application/json" } });

export const api = {
  authStatus: () => req<{ required: boolean; authenticated: boolean }>("/auth/status"),
  login: (password: string) => post<{ authenticated: boolean }>("/auth/login", { password }),
  health: () => req<Health>("/health"),
  personas: () => req<Persona[]>("/personas"),
  meta: () => req<{ departments: string[]; sensitivities: string[]; doc_types: string[] }>("/meta"),
  suggestions: () => req<string[]>("/suggestions"),
  sources: () => req<{ active: { name: string; documents: number; simulated: boolean }[];
    planned: { name: string; description: string }[] }>("/sources"),
  documents: () => req<{ documents: DocumentMeta[]; hidden_count: number }>("/documents"),
  recentDocuments: () => req<DocumentMeta[]>("/documents/recent"),
  stories: () => req<DocumentMeta[]>("/documents/stories"),
  document: (id: string) => req<DocumentMeta>(`/documents/${id}`),
  deleteDocument: (id: string) => req<void>(`/documents/${id}`, { method: "DELETE" }),
  reindex: (id: string) => req<void>(`/documents/${id}/reindex`, { method: "POST" }),
  upload: (form: FormData) => req<DocumentMeta>("/documents", { method: "POST", body: form }),
  conversations: () => req<Conversation[]>("/conversations"),
  conversation: (id: string) => req<Conversation & { messages: Message[] }>(`/conversations/${id}`),
  deleteConversation: (id: string) => req<void>(`/conversations/${id}`, { method: "DELETE" }),
  search: (q: string, mode: SearchMode, filters: Record<string, string> = {}, limit = 10) => {
    const params = new URLSearchParams({ q, mode, limit: String(limit) });
    Object.entries(filters).forEach(([k, v]) => v && params.set(k, v));
    return req<SearchResponse>(`/search?${params}`);
  },
  audit: (limit = 50) => req<{ scope: "all" | "own"; records: AuditRecord[] }>(`/audit?limit=${limit}`),
  metricsOverview: (days: number) => req<MetricsOverview>(`/metrics/overview?days=${days}`),
  playgroundConfig: () => req<PlaygroundDefaults>("/playground/config"),
  playgroundRun: (question: string, cfg: RunConfig) => post<PlaygroundResult>("/playground/run", { question, ...cfg }),
  chunkPreview: (document_id: string, chunk_size: number, chunk_overlap: number) =>
    post<ChunkPreview>("/playground/chunks", { document_id, chunk_size, chunk_overlap }),
  evalQuestions: () => req<EvalQuestion[]>("/evals/questions"),
  evalRuns: () => req<EvalRun[]>("/evals/runs"),
  evalRun: (id: string) => req<EvalRun>(`/evals/runs/${id}`),
  runEval: (cfg: RunConfig & { label?: string }) => post<EvalRun>("/evals/runs", cfg),
  feedback: (message_id: string, rating: number) =>
    req("/feedback", { method: "POST", body: JSON.stringify({ message_id, rating }),
      headers: { "Content-Type": "application/json" } }),
};

export type StreamEvent = { event: string; data: any };

/** POST a question and yield Server-Sent Events as they arrive. */
export async function* streamChat(question: string, conversationId?: string | null,
                                  signal?: AbortSignal): AsyncGenerator<StreamEvent> {
  const res = await fetch("/api/chat/stream", {
    method: "POST", signal,
    headers: headers({ "Content-Type": "application/json" }),
    body: JSON.stringify({ question, conversation_id: conversationId ?? null }),
  });
  if (!res.ok || !res.body) {
    let detail = `Chat request failed (${res.status})`;
    try { detail = (await res.json()).detail ?? detail; } catch { /* not json */ }
    if (res.status === 401) window.location.reload();
    throw new Error(detail);
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    let idx;
    while ((idx = buf.indexOf("\n\n")) >= 0) {
      const block = buf.slice(0, idx);
      buf = buf.slice(idx + 2);
      let event = "message", data = "";
      for (const line of block.split("\n")) {
        if (line.startsWith("event: ")) event = line.slice(7);
        else if (line.startsWith("data: ")) data += line.slice(6);
      }
      if (data) yield { event, data: JSON.parse(data) };
    }
  }
}
