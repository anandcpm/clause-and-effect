"""Step 10: the RAG chat service — retrieve, prompt, stream, cite, log.

Emits a sequence of events consumed by the API layer as Server-Sent Events:
  conversation -> retrieval -> token* -> done
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Iterator

from app.context import guardrails
from app.context.governance import audit_record
from app.context.ranking import EnterpriseRanker, apply_budget, drop_superseded
from app.core.config import Settings
from app.db.repository import Repository
from app.observability.pricing import cost_usd
from app.permissions.personas import Persona
from app.providers.llm.base import ChatMessage, LLMProvider, StreamResult
from app.providers.vectorstore.base import VectorHit

from .prompts import INSUFFICIENT_PHRASE, build_messages, cited_numbers, followup_messages
from .retriever import Retriever
from .safety import looks_like_injection

log = logging.getLogger(__name__)

NO_EVIDENCE_ANSWER = (
    f"{INSUFFICIENT_PHRASE} to answer that.\n\n"
    "No passages you have access to were relevant enough to support a grounded answer. "
    "Try rephrasing, ask about a specific customer, product or policy, or check the "
    "Knowledge Hub to see which documents are indexed."
)


@dataclass
class Event:
    type: str
    data: dict


def source_payload(n: int, h: VectorHit) -> dict:
    m = h.metadata
    return {
        "n": n, "document_id": m.get("document_id"), "title": m.get("title"),
        "heading": m.get("heading"), "department": m.get("department"),
        "doc_type": m.get("doc_type"), "source": m.get("source"),
        "sensitivity": m.get("sensitivity"), "chunk_index": m.get("chunk_index"),
        "similarity": h.similarity, "excerpt": h.text, "cited": False,
        "flagged": looks_like_injection(h.text),
    }


class ChatService:
    """The Assistant runs with the enterprise context layer on: enterprise ranking, input and
    context guardrails, and an audit record per answer (see app/context). Output guardrails
    are Playground-only because the answer is streamed token by token."""

    def __init__(self, settings: Settings, repo: Repository, retriever: Retriever,
                 llm: LLMProvider, ranker: EnterpriseRanker | None = None):
        self.s = settings
        self.repo = repo
        self.retriever = retriever
        self.llm = llm
        self.ranker = ranker or EnterpriseRanker(repo)

    def _history(self, conv_id: str) -> list[ChatMessage]:
        msgs = self.repo.list_messages(conv_id)[-(self.s.history_turns * 2):]
        return [ChatMessage(m["role"], m["content"]) for m in msgs]

    def _cost(self, prompt: int, completion: int, emb: int) -> float:
        return cost_usd(self.s, self.llm.name, self.llm.model, prompt, completion, emb,
                        self.retriever.embeddings.name)

    def _followups(self, question: str, answer: str, sources: list[dict]) -> list[str]:
        try:
            titles = list(dict.fromkeys(s["title"] for s in sources))[:5]
            text, _ = self.llm.complete(followup_messages(question, answer, titles),
                                        temperature=0.5, model=self.s.llm_aux_model)
            lines = [ln.strip(" -•*0123456789.").strip() for ln in text.splitlines()]
            return [ln for ln in lines if len(ln) > 8][:3]
        except Exception:  # noqa: BLE001 - follow-ups are a nice-to-have
            log.warning("Follow-up generation failed", exc_info=True)
            return []

    def stream(self, question: str, persona: Persona, conversation_id: str | None = None,
               owner: str = "") -> Iterator[Event]:
        t_start = time.perf_counter()
        conv = self.repo.get_conversation(conversation_id) if conversation_id else None
        if not conv or conv["persona"] != persona.id or conv.get("owner", "") != owner:
            conv = self.repo.create_conversation(persona.id, question, owner)
        history = self._history(conv["id"])
        # Input guardrails: PII is redacted before it is stored, embedded or sent anywhere.
        question, checks, blocked = guardrails.check_input(question, self.s.guardrails_enabled)
        user_msg = self.repo.add_message(conv["id"], "user", question)
        yield Event("conversation", {"conversation_id": conv["id"], "title": conv["title"],
                                     "user_message_id": user_msg["id"]})

        # Retrieve (permission-filtered), rank with enterprise signals, screen the context --
        k = self.s.top_k * 3 if self.s.enterprise_ranking else self.s.top_k
        r = self.retriever.retrieve(question, persona, k, self.s.similarity_threshold)
        if blocked:
            basic, r.hits, r.blocked_count = [], [], 0
        elif self.s.enterprise_ranking:
            docs = self.ranker.doc_info()
            ranked = self.ranker.rerank(r.hits, [h.similarity for h in r.hits], persona, docs)
            ranked, _ = drop_superseded(ranked, docs)
            ranked, _ = apply_budget(ranked)
            basic, r.hits = r.hits[: self.s.top_k], [x.hit for x in ranked[: self.s.top_k]]
        else:
            basic = r.hits
        r.hits, ctx_check, poisoned = guardrails.check_context(r.hits, self.s.guardrails_enabled,
                                                               basic)
        checks.append(ctx_check)
        quarantined = len(poisoned) if self.s.guardrails_enabled else 0
        sources = [source_payload(i, h) for i, h in enumerate(r.hits, start=1)]
        yield Event("retrieval", {
            "sources": sources, "blocked_count": r.blocked_count, "threshold": r.threshold,
            "below_threshold": len(r.below_threshold), "retrieval_ms": r.latency_ms,
            "quarantined": quarantined,
        })

        # Generate -------------------------------------------------------------
        t_llm = time.perf_counter()
        result = StreamResult()
        if blocked:
            answer = guardrails.BLOCKED_ANSWER
            for word in answer.split(" "):
                yield Event("token", {"text": word + " "})
        elif r.hits:
            messages = build_messages(question, r.hits, history)
            for delta in self.llm.stream_chat(messages, temperature=self.s.llm_temperature,
                                              result=result):
                yield Event("token", {"text": delta})
            answer = result.text
        else:
            answer = NO_EVIDENCE_ANSWER
            for word in answer.split(" "):
                yield Event("token", {"text": word + " "})
        llm_ms = round((time.perf_counter() - t_llm) * 1000, 1)

        insufficient = not blocked and ((not r.hits) or
                                        INSUFFICIENT_PHRASE.lower() in answer.lower())
        for n in cited_numbers(answer, len(sources)):
            sources[n - 1]["cited"] = True
        followups = [] if insufficient or blocked else self._followups(question, answer, sources)

        u = result.usage
        cost = self._cost(u.prompt_tokens, u.completion_tokens, r.embedding_tokens)
        meta = {
            "insufficient_evidence": insufficient, "followups": followups,
            "blocked_count": r.blocked_count, "persona": persona.id,
            "quarantined": quarantined, "guardrail_blocked": blocked,
            "llm_provider": self.llm.name, "llm_model": self.llm.model,
            "usage": {"prompt_tokens": u.prompt_tokens, "completion_tokens": u.completion_tokens,
                      "embedding_tokens": r.embedding_tokens, "estimated": u.estimated},
            "cost_usd": cost, "retrieval_ms": r.latency_ms, "llm_ms": llm_ms,
            "total_ms": round((time.perf_counter() - t_start) * 1000, 1),
        }
        msg = self.repo.add_message(conv["id"], "assistant", answer, sources=sources, meta=meta)
        self.repo.log_request({
            "conversation_id": conv["id"], "persona": persona.id,
            "llm_provider": self.llm.name, "llm_model": self.llm.model,
            "embedding_provider": self.retriever.embeddings.name,
            "prompt_tokens": u.prompt_tokens, "completion_tokens": u.completion_tokens,
            "embedding_tokens": r.embedding_tokens, "tokens_estimated": int(u.estimated),
            "cost_usd": cost, "retrieval_ms": r.latency_ms, "llm_ms": llm_ms,
            "total_ms": meta["total_ms"], "chunks_retrieved": len(r.hits),
            "chunks_blocked": r.blocked_count,
            "top_similarity": r.hits[0].similarity if r.hits else None,
            "insufficient_evidence": int(insufficient),
            "kind": "chat", "retrieval_mode": "semantic",
        })
        self.repo.log_audit(audit_record(
            persona=persona, kind="chat", sources=sources, withheld=r.blocked_count,
            checks=[c.as_dict() for c in checks],
            outcome="blocked" if blocked else "insufficient_evidence" if insufficient
            else "answered",
            config={"mode": "rag", "retrieval": "semantic",
                    "ranking": "enterprise" if self.s.enterprise_ranking else "relevance",
                    "guardrails": self.s.guardrails_enabled, "model": self.llm.model}))
        if self.s.log_sensitive_content:
            log.info("Q: %s | A: %s", question, answer[:200])
        log.info("chat persona=%s chunks=%d blocked=%d insufficient=%s total_ms=%s",
                 persona.id, len(r.hits), r.blocked_count, insufficient, meta["total_ms"])
        yield Event("done", {"message_id": msg["id"], "content": answer, "sources": sources,
                             **meta})
