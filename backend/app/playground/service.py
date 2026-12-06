"""AI Playground: run one question through a configurable pipeline and show every step.

Unlike the Assistant (streaming, conversation history), a Playground run is a single,
stateless request that returns the whole picture at once: what was retrieved, the exact
prompt sent to the model, the answer, tokens, cost and latency. The evaluation runner reuses
it, so "what the Playground shows" and "what the evals measure" are the same code path.

Knobs:
* mode       - "rag" (retrieve, then answer from sources) or "llm_only" (no retrieval at all)
* retrieval  - "semantic" (embeddings), "keyword" (BM25) or "hybrid" (RRF of both)
* top_k, threshold, temperature, model, system_prompt
"""
from __future__ import annotations

import logging
import time
from dataclasses import asdict, dataclass

from app.core.config import Settings
from app.db.repository import Repository
from app.ingestion.chunker import chunk_text
from app.observability.pricing import cost_usd
from app.permissions.personas import Persona
from app.providers.llm.base import ChatMessage, LLMProvider, Usage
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


@dataclass
class RunConfig:
    mode: str = "rag"
    retrieval: str = "semantic"
    top_k: int = 5
    threshold: float | None = None  # None = the embedding model's default
    temperature: float | None = None  # None = settings.llm_temperature
    model: str | None = None  # None = the configured model
    system_prompt: str | None = None  # None = the default for the mode


@dataclass
class Retrieved:
    hits: list[VectorHit]
    scores: list[dict]  # per hit: similarity / bm25 / rrf and ranks
    blocked_count: int
    below_threshold: int
    latency_ms: float
    embedding_tokens: int


def _keyword_hit(r: dict) -> VectorHit:
    meta = {k: r.get(k) for k in ("document_id", "title", "heading", "department", "doc_type",
                                  "source", "sensitivity", "chunk_index")}
    return VectorHit(id=r["chunk_id"], text=r["text"], metadata=meta, similarity=0.0)


class PlaygroundService:
    def __init__(self, settings: Settings, repo: Repository, retriever: Retriever,
                 search: SearchService, llm: LLMProvider):
        self.s = settings
        self.repo = repo
        self.retriever = retriever
        self.search = search
        self.llm = llm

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
            "modes": list(MODES), "retrievals": list(RETRIEVALS),
        }

    # ---- retrieval ----------------------------------------------------------------
    def _retrieve(self, q: str, persona: Persona, cfg: RunConfig, threshold: float) -> Retrieved:
        t0 = time.perf_counter()
        sem_hits: list[VectorHit] = []
        kw_rows: list[dict] = []
        blocked = below = emb_tokens = 0
        if cfg.retrieval in ("semantic", "hybrid"):
            # Hybrid over-fetches so fusion has two full candidate lists to merge.
            k = cfg.top_k * 2 if cfg.retrieval == "hybrid" else cfg.top_k
            r = self.retriever.retrieve(q, persona, k, threshold)
            sem_hits, below = r.hits, len(r.below_threshold)
            blocked, emb_tokens = r.blocked_count, r.embedding_tokens
        if cfg.retrieval in ("keyword", "hybrid"):
            k = cfg.top_k * 2 if cfg.retrieval == "hybrid" else cfg.top_k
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

        order = {"semantic": lambda cid: by_id[cid].similarity,
                 "keyword": lambda cid: bm25[cid], "hybrid": rrf}[cfg.retrieval]
        ids = sorted(by_id, key=order, reverse=True)[: cfg.top_k]
        scores = [{"similarity": by_id[c].similarity if c in sem_rank else None,
                   "bm25": round(bm25[c], 3) if c in bm25 else None,
                   "rrf": round(rrf(c), 5) if cfg.retrieval == "hybrid" else None,
                   "semantic_rank": sem_rank.get(c), "keyword_rank": kw_rank.get(c)} for c in ids]
        return Retrieved([by_id[c] for c in ids], scores, blocked, below,
                         round((time.perf_counter() - t0) * 1000, 1), emb_tokens)

    # ---- one run ------------------------------------------------------------------
    def run(self, question: str, persona: Persona, cfg: RunConfig, kind: str = "playground") -> dict:
        if cfg.mode not in MODES or cfg.retrieval not in RETRIEVALS:
            raise ValueError("unknown mode or retrieval")
        t0 = time.perf_counter()
        model = cfg.model if cfg.model and self.llm.name != "mock" else self.llm.model
        temperature = self.s.llm_temperature if cfg.temperature is None else cfg.temperature
        threshold = self.default_threshold if cfg.threshold is None else cfg.threshold

        ret: Retrieved | None = None
        sources: list[dict] = []
        if cfg.mode == "rag":
            ret = self._retrieve(question, persona, cfg, threshold)
            for i, (h, sc) in enumerate(zip(ret.hits, ret.scores), start=1):
                sources.append({**source_payload(i, h), **sc})
            messages = (build_messages(question, ret.hits, [], cfg.system_prompt)
                        if ret.hits else None)
        else:
            messages = [ChatMessage("system", cfg.system_prompt or LLM_ONLY_SYSTEM_PROMPT),
                        ChatMessage("user", question)]

        t_llm = time.perf_counter()
        if messages is None:  # insufficient-evidence gate: no usable context, no LLM call
            answer, usage = NO_EVIDENCE_ANSWER, Usage()
        else:
            answer, usage = self.llm.complete(messages, temperature=temperature, model=model)
        llm_ms = round((time.perf_counter() - t_llm) * 1000, 1) if messages else 0.0

        insufficient = (cfg.mode == "rag" and not sources) or \
            INSUFFICIENT_PHRASE.lower() in answer.lower()
        for n in cited_numbers(answer, len(sources)):
            sources[n - 1]["cited"] = True
        emb_tokens = ret.embedding_tokens if ret else 0
        cost = cost_usd(self.s, self.llm.name, model, usage.prompt_tokens,
                        usage.completion_tokens, emb_tokens, self.retriever.embeddings.name)
        retrieval_ms = ret.latency_ms if ret else 0.0
        total_ms = round((time.perf_counter() - t0) * 1000, 1)

        self.repo.log_request({
            "persona": persona.id, "llm_provider": self.llm.name, "llm_model": model,
            "embedding_provider": self.retriever.embeddings.name,
            "prompt_tokens": usage.prompt_tokens, "completion_tokens": usage.completion_tokens,
            "embedding_tokens": emb_tokens, "tokens_estimated": int(usage.estimated),
            "cost_usd": cost, "retrieval_ms": retrieval_ms, "llm_ms": llm_ms,
            "total_ms": total_ms, "chunks_retrieved": len(sources),
            "chunks_blocked": ret.blocked_count if ret else 0,
            "top_similarity": sources[0]["similarity"] if sources else None,
            "insufficient_evidence": int(insufficient), "kind": kind,
            "retrieval_mode": cfg.retrieval if cfg.mode == "rag" else "none",
        })
        log.info("%s persona=%s mode=%s retrieval=%s chunks=%d total_ms=%s", kind, persona.id,
                 cfg.mode, cfg.retrieval, len(sources), total_ms)
        return {
            "question": question, "persona": persona.id, "answer": answer,
            "insufficient_evidence": insufficient, "sources": sources,
            "blocked_count": ret.blocked_count if ret else 0,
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
