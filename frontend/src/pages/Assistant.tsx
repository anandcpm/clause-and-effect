import clsx from "clsx";
import { AlertTriangle, ArrowUp, History, Lock, MessageSquarePlus, ShieldAlert, Square, ThumbsDown, ThumbsUp, Trash2, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { AnswerMarkdown } from "../components/AnswerMarkdown";
import { LogoMark } from "../components/Logo";
import { SourceCard } from "../components/SourceCard";
import { api, streamChat } from "../lib/api";
import { usePersona } from "../lib/persona";
import type { Conversation, Message, Source } from "../lib/types";
import { useAsync } from "../lib/useAsync";

function AssistantMessage({ m, onFollowup }: { m: Message; onFollowup: (q: string) => void }) {
  const [showSources, setShowSources] = useState(true);
  const [rated, setRated] = useState<number | null>(null);
  const [focus, setFocus] = useState<number | null>(null);
  const cite = (s: Source) => {
    setShowSources(true); setFocus(s.n);
    setTimeout(() => document.getElementById(`source-${s.n}`)?.scrollIntoView({ behavior: "smooth", block: "nearest" }), 50);
  };
  const meta = m.meta || {};
  const cited = m.sources.filter((s) => s.cited).length;
  return (
    <div className="flex gap-3">
      <div className="mt-0.5 shrink-0"><LogoMark size={28} /></div>
      <div className="min-w-0 flex-1">
        {meta.insufficient_evidence && !m.streaming && (
          <div className="mb-2 flex items-center gap-2 rounded-lg bg-amber-50 px-3 py-2 text-xs font-medium text-amber-800 dark:bg-amber-500/10 dark:text-amber-300">
            <AlertTriangle className="h-4 w-4" />Insufficient evidence — no grounded answer was possible from documents you can access.
          </div>
        )}
        {m.error && <div className="rounded-lg bg-rose-50 p-3 text-sm text-rose-700 dark:bg-rose-500/10 dark:text-rose-300">{m.error}</div>}
        <div className={clsx(m.streaming && "cursor")}>
          {m.content ? <AnswerMarkdown text={m.content} sources={m.sources} onCite={cite} />
            : m.streaming && <span className="text-sm text-zinc-400">{m.sources.length ? "Writing a grounded answer…" : "Searching company knowledge…"}</span>}
        </div>
        {!!meta.blocked_count && !m.streaming && (
          <div className="mt-2 flex items-center gap-2 text-xs text-zinc-500">
            <Lock className="h-3.5 w-3.5" />{meta.blocked_count} relevant passage{meta.blocked_count > 1 ? "s were" : " was"} withheld by access control for your role (simulated).
          </div>
        )}
        {!!meta.quarantined && !m.streaming && (
          <div className="mt-1 flex items-center gap-2 text-xs text-zinc-500">
            <ShieldAlert className="h-3.5 w-3.5" />{meta.quarantined} passage{meta.quarantined > 1 ? "s" : ""} with embedded AI instructions kept out of the prompt by a guardrail.
          </div>
        )}
        {m.sources.length > 0 && (
          <div className="mt-3">
            <button onClick={() => setShowSources(!showSources)} className="mb-2 text-xs font-medium text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200">
              {showSources ? "Hide" : "Show"} {m.sources.length} supporting passage{m.sources.length > 1 ? "s" : ""}{!m.streaming && ` · ${cited} cited`}
            </button>
            {showSources && <div className="space-y-1.5">{m.sources.map((s) => <SourceCard key={`${s.n}-${focus === s.n}`} s={s} defaultOpen={focus === s.n} />)}</div>}
          </div>
        )}
        {!m.streaming && !m.error && (
          <>
            {!!meta.followups?.length && (
              <div className="mt-4 flex flex-wrap gap-2">
                {meta.followups.map((f) => (
                  <button key={f} onClick={() => onFollowup(f)} className="rounded-full border border-indigo-200 bg-indigo-50/50 px-3 py-1 text-xs text-indigo-700 hover:bg-indigo-100 dark:border-indigo-500/30 dark:bg-indigo-500/10 dark:text-indigo-300">{f}</button>
                ))}
              </div>
            )}
            <div className="mt-3 flex items-center gap-3 text-[11px] text-zinc-400">
              <button onClick={() => { setRated(1); api.feedback(m.id, 1); }} className={clsx("hover:text-emerald-600", rated === 1 && "text-emerald-600")} title="Helpful"><ThumbsUp className="h-3.5 w-3.5" /></button>
              <button onClick={() => { setRated(-1); api.feedback(m.id, -1); }} className={clsx("hover:text-rose-600", rated === -1 && "text-rose-600")} title="Not helpful"><ThumbsDown className="h-3.5 w-3.5" /></button>
              {meta.total_ms != null && (
                <span className="tabular-nums" title="Retrieval / LLM / total time · tokens (≈ = estimated)">
                  {meta.llm_provider}/{meta.llm_model} · retrieval {Math.round(meta.retrieval_ms ?? 0)}ms · LLM {Math.round(meta.llm_ms ?? 0)}ms ·
                  {" "}{meta.usage?.estimated ? "≈" : ""}{(meta.usage?.prompt_tokens ?? 0) + (meta.usage?.completion_tokens ?? 0)} tokens
                  {meta.cost_usd ? ` · $${meta.cost_usd.toFixed(4)}` : ""}
                </span>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  );
}

export default function Assistant() {
  const { persona, current } = usePersona();
  const [params, setParams] = useSearchParams();
  const [convId, setConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false); // phones: history is a slide-in panel
  const abortRef = useRef<AbortController | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const convs = useAsync(api.conversations, [persona]);
  const suggestions = useAsync(api.suggestions, [persona]);

  useEffect(() => { setConvId(null); setMessages([]); }, [persona]);
  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages]);

  const patchLast = (fn: (m: Message) => Message) =>
    setMessages((ms) => ms.map((m, i) => (i === ms.length - 1 ? fn(m) : m)));

  async function send(text: string) {
    const question = text.trim();
    if (!question || busy) return;
    setInput(""); setBusy(true);
    setMessages((ms) => [...ms,
      { id: `u-${crypto.randomUUID()}`, role: "user", content: question, sources: [], meta: {} },
      { id: `a-${crypto.randomUUID()}`, role: "assistant", content: "", sources: [], meta: {}, streaming: true }]);
    const ctrl = new AbortController(); abortRef.current = ctrl;
    try {
      for await (const ev of streamChat(question, convId, ctrl.signal)) {
        if (ev.event === "conversation") setConvId(ev.data.conversation_id);
        else if (ev.event === "retrieval") patchLast((m) => ({ ...m, sources: ev.data.sources }));
        else if (ev.event === "token") patchLast((m) => ({ ...m, content: m.content + ev.data.text }));
        else if (ev.event === "done") patchLast((m) => ({ ...m, id: ev.data.message_id, content: ev.data.content, sources: ev.data.sources, meta: ev.data, streaming: false }));
        else if (ev.event === "error") patchLast((m) => ({ ...m, error: ev.data.message, streaming: false }));
      }
    } catch (e: any) {
      if (e.name !== "AbortError") patchLast((m) => ({ ...m, error: String(e.message || e), streaming: false }));
    } finally {
      patchLast((m) => ({ ...m, streaming: false }));
      setBusy(false); convs.reload();
    }
  }

  // Questions arriving from the Home page search bar.
  const handledQ = useRef<string | null>(null);
  useEffect(() => {
    const q = params.get("q");
    if (q && handledQ.current !== q) { handledQ.current = q; setParams({}, { replace: true }); setConvId(null); setMessages([]); setTimeout(() => send(q), 0); }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [params]);

  async function openConversation(c: Conversation) {
    const full = await api.conversation(c.id);
    setConvId(c.id); setMessages(full.messages); setHistoryOpen(false);
  }
  const newConversation = () => { setConvId(null); setMessages([]); setHistoryOpen(false); };

  return (
    <div className="flex h-full">
      {historyOpen && <div className="fixed inset-0 z-40 bg-zinc-900/40 md:hidden" onClick={() => setHistoryOpen(false)} />}
      <aside className={clsx("w-64 shrink-0 flex-col border-r border-zinc-200 dark:border-zinc-800 md:flex",
        historyOpen ? "fixed inset-y-0 left-0 z-50 flex w-72 max-w-[85vw] bg-white pt-[env(safe-area-inset-top)] shadow-xl md:static md:z-auto md:w-64 md:bg-transparent md:pt-0 md:shadow-none dark:bg-zinc-900 md:dark:bg-transparent" : "hidden")}>
        <div className="flex items-center gap-2 p-3">
          <button className="btn-ghost flex-1 justify-start border border-zinc-200 dark:border-zinc-700" onClick={newConversation}><MessageSquarePlus className="h-4 w-4" />New conversation</button>
          <button className="btn-ghost !p-2 md:hidden" onClick={() => setHistoryOpen(false)} aria-label="Close history"><X className="h-5 w-5" /></button>
        </div>
        <div className="px-4 pb-1 text-[11px] font-medium uppercase tracking-wide text-zinc-400">History · {current?.title}</div>
        <div className="flex-1 space-y-0.5 overflow-y-auto px-2 pb-4">
          {convs.data?.map((c) => (
            <div key={c.id} className={clsx("group flex items-center rounded-lg text-sm", c.id === convId ? "bg-zinc-100 dark:bg-zinc-800" : "hover:bg-zinc-50 dark:hover:bg-zinc-800/50")}>
              <button className="min-w-0 flex-1 truncate px-2.5 py-2 text-left" onClick={() => openConversation(c)}>{c.title}</button>
              <button className="mr-1 p-1 text-zinc-400 hover:text-rose-600 md:hidden md:group-hover:block" title="Delete" onClick={async () => { await api.deleteConversation(c.id); if (c.id === convId) { setConvId(null); setMessages([]); } convs.reload(); }}><Trash2 className="h-3.5 w-3.5" /></button>
            </div>
          ))}
          {!convs.data?.length && <p className="px-2.5 py-2 text-xs text-zinc-400">No conversations yet.</p>}
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <div className="flex items-center gap-2 border-b border-zinc-200 px-3 py-2 md:hidden dark:border-zinc-800">
          <button className="btn-ghost !px-2 !py-1.5" onClick={() => setHistoryOpen(true)}><History className="h-4 w-4" />History</button>
          <div className="flex-1" />
          <button className="btn-ghost !px-2 !py-1.5" onClick={newConversation} disabled={!messages.length}><MessageSquarePlus className="h-4 w-4" />New</button>
        </div>
        <div className="flex-1 overflow-y-auto">
          <div className="mx-auto max-w-3xl space-y-8 px-4 py-6 sm:px-6 sm:py-8">
            {messages.length === 0 && (
              <div className="pt-4 text-center sm:pt-16">
                <div className="mb-4 flex justify-center"><LogoMark size={44} /></div>
                <h2 className="text-xl font-semibold">Ask Clause & Effect</h2>
                <p className="mt-1 text-sm text-zinc-500">Answers are grounded in documents your role can access, with citations.</p>
                <div className="mx-auto mt-6 grid max-w-2xl gap-2 sm:grid-cols-2">
                  {suggestions.data?.map((s) => <button key={s} onClick={() => send(s)} className="card p-3 text-left text-sm hover:border-indigo-300">{s}</button>)}
                </div>
              </div>
            )}
            {messages.map((m) => m.role === "user"
              ? <div key={m.id} className="flex justify-end"><div className="max-w-[85%] rounded-2xl rounded-br-md bg-indigo-600 px-4 py-2.5 text-sm text-white">{m.content}</div></div>
              : <AssistantMessage key={m.id} m={m} onFollowup={send} />)}
            <div ref={bottomRef} />
          </div>
        </div>
        <div className="border-t border-zinc-200 p-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] sm:p-4 dark:border-zinc-800">
          <form className="mx-auto flex max-w-3xl items-end gap-2" onSubmit={(e) => { e.preventDefault(); send(input); }}>
            <textarea rows={1} value={input} onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(input); } }}
              placeholder={`Ask as ${current?.title ?? "…"}`} className="input max-h-40 min-h-[44px] resize-none !rounded-xl !py-3" />
            {busy
              ? <button type="button" onClick={() => abortRef.current?.abort()} className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-zinc-200 dark:bg-zinc-700" title="Stop"><Square className="h-4 w-4" /></button>
              : <button className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-indigo-600 text-white hover:bg-indigo-500 disabled:opacity-40" disabled={!input.trim()}><ArrowUp className="h-5 w-5" /></button>}
          </form>
          <p className="mx-auto mt-2 max-w-3xl text-center text-[11px] text-zinc-400">AI answers can be wrong — verify against the cited sources. Synthetic demo data.</p>
        </div>
      </div>
    </div>
  );
}
