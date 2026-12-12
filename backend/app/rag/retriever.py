"""Steps 6-7: embed the question, retrieve chunks the persona may see, apply the threshold."""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from app.permissions.personas import Persona
from app.permissions.policy import can_access, counts_as_withheld, vector_filter
from app.providers.embeddings.base import EmbeddingProvider
from app.providers.vectorstore.base import VectorHit, VectorStore


@dataclass
class RetrievalResult:
    hits: list[VectorHit]  # permitted hits above the threshold, best first
    below_threshold: list[VectorHit]  # permitted hits that were too weak to use
    blocked_count: int  # relevant chunks withheld by access control (count only)
    threshold: float
    latency_ms: float
    embedding_tokens: int = 0
    query_embedding_dims: int = 0
    notes: list[str] = field(default_factory=list)
    blocked_by_sensitivity: dict[str, int] = field(default_factory=dict)


class Retriever:
    def __init__(self, embeddings: EmbeddingProvider, store: VectorStore):
        self.embeddings = embeddings
        self.store = store

    def retrieve(self, question: str, persona: Persona, top_k: int,
                 threshold: float | None = None) -> RetrievalResult:
        t0 = time.perf_counter()
        threshold = self.embeddings.default_threshold if threshold is None else threshold
        q_vec = self.embeddings.embed([question])[0]
        emb_tokens = getattr(self.embeddings, "last_token_count", 0)

        raw = self.store.query(q_vec, top_k, where=vector_filter(persona))
        # Defence in depth: re-check every hit even though the store already filtered.
        permitted = [h for h in raw if can_access(persona, h.metadata)]
        hits = [h for h in permitted if h.similarity >= threshold]
        weak = [h for h in permitted if h.similarity < threshold]

        # Transparency: how many *relevant* chunks did access control hide? Only a count is
        # kept; restricted text is discarded here and never reaches the LLM or the client.
        # Other clients' matter files are not counted at all (see counts_as_withheld).
        blocked = 0
        by_level: dict[str, int] = {}
        for h in self.store.query(q_vec, top_k):
            if h.similarity >= threshold and counts_as_withheld(persona, h.metadata):
                blocked += 1
                level = h.metadata.get("sensitivity", "department")
                by_level[level] = by_level.get(level, 0) + 1

        return RetrievalResult(
            hits=hits, below_threshold=weak, blocked_count=blocked, threshold=threshold,
            latency_ms=round((time.perf_counter() - t0) * 1000, 1),
            embedding_tokens=emb_tokens, query_embedding_dims=len(q_vec),
            blocked_by_sensitivity=by_level,
        )
