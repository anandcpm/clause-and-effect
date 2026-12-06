import type { Conversation, DocumentMeta, Health, Message, Persona, SearchMode, SearchResponse } from "./types";

let currentPersona = localStorage.getItem("persona") || "executive";
export const setApiPersona = (id: string) => { currentPersona = id; };

const headers = (extra: Record<string, string> = {}) => ({ "X-Persona": currentPersona, ...extra });

async function req<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`/api${path}`, { ...init, headers: { ...headers(), ...(init.headers || {}) } });
  if (!res.ok) {
    let detail = res.statusText;
    try { detail = (await res.json()).detail ?? detail; } catch { /* not json */ }
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

export const api = {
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
  metrics: () => req<Record<string, number | null>>("/metrics/summary"),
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
  if (!res.ok || !res.body) throw new Error(`Chat request failed (${res.status})`);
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
