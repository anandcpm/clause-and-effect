"""AI Playground: run one question through a configurable pipeline and show every step.

Unlike the Assistant (streaming, conversation history), a Playground run is a single,
stateless request that returns the whole picture at once: what was retrieved, the exact
prompt sent to the model, the answer, tokens, cost and latency. The evaluation runner reuses
it, so "what the Playground shows" and "what the evals measure" are the same code path.

Knobs:
* mode       - "rag" (retrieve, then answer from sources) or "llm_only" (no retrieval at all)
* retrieval  - "semantic" (embeddings), "keyword" (BM25) or "hybrid" (RRF of both)
* top_k, threshold, temperature, model, system_prompt
* ranking    - "relevance" (the retrieval score alone) or "enterprise" (re-rank with freshness,
               authority, lifecycle, engagement and team affinity: app/context/ranking.py)
* guardrails - enforce input/context/output guardrails, or only report what they would do

Every run follows the same stages, which the Playground draws as a pipeline:
identity -> input guardrails -> permission-aware retrieval -> ranking -> context guardrail ->
generation -> output guardrails -> audit record.
"""
from __future__ import annotations

import logging
import time
from dataclasses import asdict, dataclass, field

from app.context import guardrails
from app.context.governance import POLICY_VERSION, access_reason, audit_record, lineage
from app.context.cache import AnswerCache, access_scope, corpus_version, normalize
from app.context.ranking import (AUTHORITY, LIFECYCLE, WEIGHTS, EnterpriseRanker, apply_budget,
                                 drop_superseded)
from app.core.config import Settings
from app.db.repository import Repository
from app.ingestion.chunker import chunk_text
from app.observability.pricing import cost_usd, llm_price
from app.permissions.personas import Persona
from app.providers.llm.base import ChatMessage, LLMProvider, Usage, estimate_tokens
from app.providers.vectorstore.base import VectorHit
from app.rag.prompts import (DEFAULT_SYSTEM_PROMPT, INSUFFICIENT_PHRASE, build_messages,
                             cited_numbers)
from app.rag.retriever import Retriever
from app.rag.service import NO_EVIDENCE_ANSWER, source_payload
from app.search.service import RRF_K, SearchService

log = logging.getLogger(__name__)

LLM_ONLY_SYSTEM_PROMPT = (
    "You are a helpful assistant for employees of BetterCallAI, a legal-technology company. "
    "Answer the question as well as you can."
)

MODES = ("rag", "llm_only")
RETRIEVALS = ("semantic", "keyword", "hybrid")
RANKINGS = ("relevance", "enterprise")


@dataclass
class RunConfig:
    mode: str = "rag"
    retrieval: str = "semantic"
    top_k: int = 5
    threshold: float | None = None  # None = the embedding model's default
    temperature: float | None = None  # None = settings.llm_temperature
    model: str | None = None  # None = the configured model
    system_prompt: str | None = None  # None = the default for the mode
    ranking: str = "relevance"  # "relevance" (similarity/BM25/RRF only) or "enterprise"
    guardrails: bool = False  # enforce input/context/output guardrails (else monitor only)
    cache: bool = False  # serve repeat questions from the permission-scoped answer cache


@dataclass
class Retrieved:
    hits: list[VectorHit]
    scores: list[dict]  # per hit: similarity / bm25 / rrf, ranks and enterprise signals
    blocked_count: int
    below_threshold: int
    latency_ms: float
    embedding_tokens: int
    blocked_by_sensitivity: dict[str, int] = field(default_factory=dict)
    ranking: dict = field(default_factory=dict)
    baseline_context_tokens: int = 0
    baseline_hits: list[VectorHit] = field(default_factory=list)  # what basic RAG would send


def _keyword_hit(r: dict) -> VectorHit:
    meta = {k: r.get(k) for k in ("document_id", "title", "heading", "department", "doc_type",
                                  "source", "sensitivity", "chunk_index")}
    return VectorHit(id=r["chunk_id"], text=r["text"], metadata=meta, similarity=0.0)


class PlaygroundService:
    def __init__(self, settings: Settings, repo: Repository, retriever: Retriever,
                 search: SearchService, llm: LLMProvider, ranker: EnterpriseRanker | None = None):
        self.s = settings
        self.repo = repo
        self.retriever = retriever
        self.search = search
        self.llm = llm
        self.ranker = ranker or EnterpriseRanker(repo)
        self.cache = AnswerCache()

    # ---- configuration ------------------------------------------------------------
    @property
    def default_threshold(self) -> float:
        return (self.s.similarity_threshold if self.s.similarity_threshold is not None
                else self.retriever.embeddings.default_threshold)

    def models(self) -> list[str]:
        return self.s.playground_model_list if self.llm.name != "mock" else [self.llm.model]

    def defaults(self) -> dict:
        return {
            "llm_provider": self.llm.name, "embedding_provider": self.retriever.embeddings.name,
            "embedding_model": self.retriever.embeddings.model,
            "offline_mode": self.llm.name == "mock",
            "models": self.models(), "model": self.llm.model,
            "temperature": self.s.llm_temperature, "top_k": self.s.top_k,
            "threshold": self.default_threshold,
            "system_prompt_rag": DEFAULT_SYSTEM_PROMPT,
            "system_prompt_llm_only": LLM_ONLY_SYSTEM_PROMPT,
            "chunk_size": self.s.chunk_size, "chunk_overlap": self.s.chunk_overlap,
            "modes": list(MODES), "retrievals": list(RETRIEVALS), "rankings": list(RANKINGS),
            "ranking_weights": WEIGHTS, "authority": AUTHORITY, "lifecycle": LIFECYCLE,
        }

    # ---- retrieval ----------------------------------------------------------------
    def _retrieve(self, q: str, persona: Persona, cfg: RunConfig, threshold: float,
                  docs: dict[str, dict]) -> Retrieved:
        t0 = time.perf_counter()
        enterprise = cfg.ranking == "enterprise"
        # Hybrid over-fetches so fusion has two full candidate lists to merge; enterprise
        # ranking over-fetches so its signals have candidates to promote.
        k = cfg.top_k * 2 if cfg.retrieval == "hybrid" else cfg.top_k
        if enterprise:
            k = max(k, cfg.top_k * 3)
        sem_hits: list[VectorHit] = []
        kw_rows: list[dict] = []
        blocked = below = emb_tokens = 0
        by_level: dict[str, int] = {}
        if cfg.retrieval in ("semantic", "hybrid"):
            r = self.retriever.retrieve(q, persona, k, threshold)
            sem_hits, below = r.hits, len(r.below_threshold)
            blocked, emb_tokens = r.blocked_count, r.embedding_tokens
            by_level = r.blocked_by_sensitivity
        if cfg.retrieval in ("keyword", "hybrid"):
            kw_rows, kw_blocked = self.search.keyword_chunks(q, persona, k)
            blocked = max(blocked, kw_blocked)

        sem_rank = {h.id: i for i, h in enumerate(sem_hits, 1)}
        kw_rank = {r["chunk_id"]: i for i, r in enumerate(kw_rows, 1)}
        bm25 = {r["chunk_id"]: r["bm25"] for r in kw_rows}
        by_id: dict[str, VectorHit] = {h.id: h for h in sem_hits}
        for r in kw_rows:
            by_id.setdefault(r["chunk_id"], _keyword_hit(r))

        def rrf(cid: str) -> float:
            return sum(1 / (RRF_K + ranks[cid]) for ranks in (sem_rank, kw_rank) if cid in ranks)

        base = {"semantic": lambda cid: by_id[cid].similarity,
                "keyword": lambda cid: bm25[cid], "hybrid": rrf}[cfg.retrieval]
        pool = sorted(by_id, key=base, reverse=True)
        if cfg.retrieval != "hybrid" and not enterprise:
            pool = pool[: cfg.top_k]
        extra: dict[str, dict] = {}
        ranking = {"mode": cfg.ranking, "pool": len(pool), "moved": 0, "pushed_out": []}
        if enterprise:
            ranked = self.ranker.rerank([by_id[c] for c in pool], [base(c) for c in pool],
                                        persona, docs)
            ranked, stale = drop_superseded(ranked, docs)
            ranked, pruned = apply_budget(ranked)
            ids = [r.hit.id for r in ranked[: cfg.top_k]]
            for pos, r in enumerate(ranked, 1):
                extra[r.hit.id] = {"base_rank": r.base_rank, "relevance": r.relevance,
                                   "signals": r.signals, "enterprise_score": r.score,
                                   "reasons": r.reasons, "final_rank": pos}
            ranking["moved"] = sum(1 for c in ids if extra[c]["base_rank"] != extra[c]["final_rank"])
            # Passages relevance alone would have used, but enterprise ranking left out.
            ranking["pushed_out"] = [
                {"title": r.hit.metadata.get("title"), "heading": r.hit.metadata.get("heading"),
                 "base_rank": r.base_rank, "reasons": r.reasons}
                for r in sorted(stale + pruned + ranked[cfg.top_k:], key=lambda r: r.base_rank)
                if r.base_rank <= cfg.top_k]
        else:
            ids = pool[: cfg.top_k]
        scores = [{"similarity": by_id[c].similarity if c in sem_rank else None,
                   "bm25": round(bm25[c], 3) if c in bm25 else None,
                   "rrf": round(rrf(c), 5) if cfg.retrieval == "hybrid" else None,
                   "semantic_rank": sem_rank.get(c), "keyword_rank": kw_rank.get(c),
                   **extra.get(c, {})} for c in ids]
        # What basic RAG would have sent: the top_k passages by relevance alone.
        basic = [by_id[c] for c in pool[: cfg.top_k]]
        return Retrieved([by_id[c] for c in ids], scores, blocked, below,
                         round((time.perf_counter() - t0) * 1000, 1), emb_tokens, by_level,
                         ranking, sum(estimate_tokens(h.text) for h in basic), basic)

    # ---- one run ------------------------------------------------------------------
    def run(self, question: str, persona: Persona, cfg: RunConfig, kind: str = "playground") -> dict:
        if cfg.mode not in MODES or cfg.retrieval not in RETRIEVALS or cfg.ranking not in RANKINGS:
            raise ValueError("unknown mode, retrieval or ranking")
        t0 = time.perf_counter()
        model = cfg.model if cfg.model and self.llm.name != "mock" else self.llm.model
        temperature = self.s.llm_temperature if cfg.temperature is None else cfg.temperature
        threshold = self.default_threshold if cfg.threshold is None else cfg.threshold
        rag = cfg.mode == "rag"
        docs = self.ranker.doc_info() if rag else {}

        # 1. Input guardrails (always evaluated; enforced only when cfg.guardrails)
        q_used, checks, blocked = guardrails.check_input(question, cfg.guardrails)

        # Cache: same question, same access scope, same corpus and settings -> no LLM call.
        cache_key = None
        if cfg.cache and rag and not blocked:
            cache_key = (normalize(q_used), access_scope(persona), corpus_version(docs), model,
                         temperature, threshold, cfg.top_k, cfg.retrieval, cfg.ranking,
                         cfg.guardrails, cfg.system_prompt)
            if (hit := self.cache.get(cache_key)) is not None:
                return self._cached(hit, question, persona, cfg, kind, checks, t0)

        # 2. Permission-aware retrieval + ranking, 3. context guardrail
        ret: Retrieved | None = None
        sources: list[dict] = []
        quarantined: list[dict] = []
        hits: list[VectorHit] = []
        if rag and not blocked:
            ret = self._retrieve(q_used, persona, cfg, threshold, docs)
            hits, ctx_check, poisoned = guardrails.check_context(ret.hits, cfg.guardrails,
                                                                 ret.baseline_hits)
            checks.append(ctx_check)
            if cfg.guardrails:
                quarantined = [{"title": h.metadata.get("title"),
                                "heading": h.metadata.get("heading")} for h in poisoned]
            kept = {h.id for h in hits}
            n = 0
            for h, sc in zip(ret.hits, ret.scores):
                gov = {"access": access_reason(persona, h.metadata),
                       **lineage(docs.get(h.metadata.get("document_id")), docs)}
                if h.id not in kept:
                    continue
                n += 1
                sources.append({**source_payload(n, h), **sc, **gov})

        if blocked:
            messages = None
        elif rag:
            messages = build_messages(q_used, hits, [], cfg.system_prompt) if hits else None
        else:
            messages = [ChatMessage("system", cfg.system_prompt or LLM_ONLY_SYSTEM_PROMPT),
                        ChatMessage("user", q_used)]

        # 4. Generate (insufficient-evidence gate: no usable context, no LLM call)
        t_llm = time.perf_counter()
        if blocked:
            answer, usage = guardrails.BLOCKED_ANSWER, Usage()
        elif messages is None:
            answer, usage = NO_EVIDENCE_ANSWER, Usage()
        else:
            answer, usage = self.llm.complete(messages, temperature=temperature, model=model)
        llm_ms = round((time.perf_counter() - t_llm) * 1000, 1) if messages else 0.0

        insufficient = not blocked and ((rag and not sources) or
                                        INSUFFICIENT_PHRASE.lower() in answer.lower())
        # 5. Output guardrails
        if not blocked:
            answer, out_checks = guardrails.check_output(answer, q_used, cfg.guardrails, rag,
                                                         insufficient)
            checks.extend(out_checks)
        for n in cited_numbers(answer, len(sources)):
            sources[n - 1]["cited"] = True
        emb_tokens = ret.embedding_tokens if ret else 0
        cost = cost_usd(self.s, self.llm.name, model, usage.prompt_tokens,
                        usage.completion_tokens, emb_tokens, self.retriever.embeddings.name)
        retrieval_ms = ret.latency_ms if ret else 0.0
        total_ms = round((time.perf_counter() - t0) * 1000, 1)
        withheld = ret.blocked_count if ret else 0
        check_dicts = [c.as_dict() for c in checks]
        savings = self._savings(ret, hits, blocked, model, temperature)

        self.repo.log_request({
            "persona": persona.id, "llm_provider": self.llm.name, "llm_model": model,
            "embedding_provider": self.retriever.embeddings.name,
            "prompt_tokens": usage.prompt_tokens, "completion_tokens": usage.completion_tokens,
            "embedding_tokens": emb_tokens, "tokens_estimated": int(usage.estimated),
            "cost_usd": cost, "retrieval_ms": retrieval_ms, "llm_ms": llm_ms,
            "total_ms": total_ms, "chunks_retrieved": len(sources),
            "chunks_blocked": withheld,
            "top_similarity": sources[0]["similarity"] if sources else None,
            "insufficient_evidence": int(insufficient), "kind": kind,
            "retrieval_mode": cfg.retrieval if rag else "none",
        })
        # 6. Governance: metadata-only audit record (no question or answer text)
        outcome = "blocked" if blocked else "insufficient_evidence" if insufficient else "answered"
        audit_id = self.repo.log_audit(audit_record(
            persona=persona, kind=kind, sources=sources, withheld=withheld, checks=check_dicts,
            outcome=outcome, config={"mode": cfg.mode, "retrieval": cfg.retrieval if rag else None,
                                     "ranking": cfg.ranking if rag else None,
                                     "guardrails": cfg.guardrails, "model": model}))
        log.info("%s persona=%s mode=%s retrieval=%s ranking=%s guardrails=%s chunks=%d "
                 "outcome=%s total_ms=%s", kind, persona.id, cfg.mode, cfg.retrieval,
                 cfg.ranking, cfg.guardrails, len(sources), outcome, total_ms)
        result = {
            "question": question, "persona": persona.id, "answer": answer,
            "insufficient_evidence": insufficient, "blocked": blocked, "sources": sources,
            "blocked_count": withheld,
            "below_threshold": ret.below_threshold if ret else 0,
            "llm_called": messages is not None,
            "prompt": [{"role": m.role, "content": m.content} for m in messages or []],
            "usage": {"prompt_tokens": usage.prompt_tokens,
                      "completion_tokens": usage.completion_tokens,
                      "embedding_tokens": emb_tokens, "estimated": usage.estimated},
            "cost_usd": cost,
            "latency": {"retrieval_ms": retrieval_ms, "llm_ms": llm_ms, "total_ms": total_ms},
            "config": {**asdict(cfg), "model": model, "temperature": temperature,
                       "threshold": threshold, "llm_provider": self.llm.name},
            "guardrails": check_dicts,
            "ranking": ret.ranking if ret else None,
            "quarantined": quarantined,
            "governance": {"audit_id": audit_id, "policy": POLICY_VERSION, "outcome": outcome,
                           "withheld_by_sensitivity": ret.blocked_by_sensitivity if ret else {}},
            "savings": savings,
        }
        if cache_key and outcome == "answered":
            self.cache.put(cache_key, result)
        return result

    # ---- cost savings ---------------------------------------------------------------
    def _price_in(self, model: str) -> float:
        return 0.0 if self.llm.name == "mock" else llm_price(self.s, model)[0] / 1e6

    def _savings(self, ret: Retrieved | None, hits: list[VectorHit], blocked: bool,
                 model: str, temperature: float) -> dict:
        """Tokens and dollars the enterprise layer avoided, versus basic RAG on the same question."""
        if blocked:  # no retrieval, no LLM call: estimate what a normal RAG call would have cost
            est = estimate_tokens(DEFAULT_SYSTEM_PROMPT) + 5 * self.s.chunk_size // 4
            return {"cache_hit": False, "llm_call_avoided": True, "tokens_saved": est,
                    "usd_saved": round(est * self._price_in(model), 6),
                    "reasons": ["Blocked before retrieval: no embedding or LLM call was made"]}
        if not ret:
            return {"cache_hit": False, "llm_call_avoided": False, "tokens_saved": 0,
                    "usd_saved": 0.0, "reasons": []}
        sent = sum(estimate_tokens(h.text) for h in hits)
        saved = max(0, ret.baseline_context_tokens - sent)
        reasons = []
        if ret.ranking.get("pushed_out"):
            reasons.append(f"{len(ret.ranking['pushed_out'])} outdated or low-value passage(s) "
                           "left out of the prompt")
        poisoned = [h for h in ret.baseline_hits if guardrails.looks_like_injection(h.text)]
        if poisoned:
            reasons.append(f"{len(poisoned)} poisoned passage(s) kept out of the prompt")
        return {"cache_hit": False, "llm_call_avoided": not hits and ret.baseline_context_tokens > 0,
                "tokens_saved": saved, "usd_saved": round(saved * self._price_in(model), 6),
                "reasons": reasons}

    def _cached(self, hit: dict, question: str, persona: Persona, cfg: RunConfig, kind: str,
                checks: list, t0: float) -> dict:
        total_ms = round((time.perf_counter() - t0) * 1000, 1)
        self.repo.log_request({
            "persona": persona.id, "llm_provider": self.llm.name,
            "llm_model": hit["config"]["model"], "embedding_provider": self.retriever.embeddings.name,
            "prompt_tokens": 0, "completion_tokens": 0, "embedding_tokens": 0,
            "tokens_estimated": 0, "cost_usd": 0.0, "retrieval_ms": 0.0, "llm_ms": 0.0,
            "total_ms": total_ms, "chunks_retrieved": len(hit["sources"]),
            "chunks_blocked": hit["blocked_count"], "top_similarity": None,
            "insufficient_evidence": 0, "kind": kind, "retrieval_mode": cfg.retrieval,
        })
        check_dicts = [c.as_dict() for c in checks]
        audit_id = self.repo.log_audit(audit_record(
            persona=persona, kind=kind, sources=hit["sources"], withheld=hit["blocked_count"],
            checks=check_dicts, outcome="answered",
            config={"mode": cfg.mode, "retrieval": cfg.retrieval, "ranking": cfg.ranking,
                    "guardrails": cfg.guardrails, "model": hit["config"]["model"],
                    "cache_hit": True}))
        saved_tokens = hit["usage"]["prompt_tokens"] + hit["usage"]["completion_tokens"]
        return {
            **hit, "question": question, "persona": persona.id, "llm_called": False,
            "guardrails": [*check_dicts, *[g for g in hit["guardrails"] if g["stage"] != "input"]],
            "usage": {**hit["usage"], "prompt_tokens": 0, "completion_tokens": 0,
                      "embedding_tokens": 0},
            "cost_usd": 0.0,
            "latency": {"retrieval_ms": 0.0, "llm_ms": 0.0, "total_ms": total_ms},
            "governance": {**hit["governance"], "audit_id": audit_id},
            "savings": {"cache_hit": True, "llm_call_avoided": True, "tokens_saved": saved_tokens,
                        "usd_saved": hit["cost_usd"],
                        "reasons": ["Answered from the permission-scoped cache: same question, "
                                    "same access, same documents, within the last hour"]},
        }

    # ---- chunking preview ---------------------------------------------------------
    def chunk_preview(self, doc: dict, chunk_size: int, chunk_overlap: int) -> dict:
        """Re-chunk one document with different settings, without re-indexing anything."""
        chunks = chunk_text(doc.get("content") or "", chunk_size, chunk_overlap)
        sizes = [len(c.text) for c in chunks]
        return {
            "document_id": doc["id"], "title": doc["title"], "chars": len(doc.get("content") or ""),
            "chunk_size": chunk_size, "chunk_overlap": chunk_overlap,
            "indexed_chunks": doc.get("chunk_count"),
            "indexed_settings": {"chunk_size": self.s.chunk_size,
                                 "chunk_overlap": self.s.chunk_overlap},
            "count": len(chunks),
            "avg_chars": round(sum(sizes) / len(sizes)) if sizes else 0,
            "chunks": [{"index": c.index, "heading": c.heading, "text": c.text,
                        "chars": len(c.text)} for c in chunks],
        }
