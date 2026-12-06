"""Enterprise Search (Phase 2): keyword, semantic and hybrid retrieval without an LLM.

* keyword  — SQLite FTS5 with BM25 ranking. Great at exact terms, names and codes
             ("Orbitkite", "Sev-1", "REJECT TEST LLC"); blind to synonyms.
* semantic — vector similarity in ChromaDB. Finds passages with similar *meaning*
             (with a real embedding model); can miss rare exact terms.
* hybrid   — Reciprocal Rank Fusion (RRF) of both ranked lists: each result scores
             sum(1 / (60 + rank)) over the lists it appears in, so passages that rank well
             in either list rise, and passages strong in both rise most.

Permissions are enforced exactly as in the assistant: in the query itself (SQL clause /
Chroma filter) and again in Python for every hit. Restricted documents only appear as a count.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass

from app.db.repository import Repository
from app.permissions.personas import Persona
from app.permissions.policy import can_access, vector_filter
from app.providers.embeddings.base import EmbeddingProvider
from app.providers.vectorstore.base import VectorStore

MODES = ("keyword", "semantic", "hybrid")
RRF_K = 60
_WORD = re.compile(r"[a-z0-9]+")
_STOP = set(
    "a an the and or of to in on for with is are was were be by at as it its this that what "
    "which who how why when do does did our we you your i me my from about can should will "
    "has have had not but if so than then there their they them these those any all us over "
    "into out up get got just also more most very".split()
)

EXPLANATIONS = {
    "keyword": "BM25 keyword score: higher when your words appear often in a passage but rarely "
               "elsewhere. Title matches count 3x. Exact words only (with simple stemming).",
    "semantic": "Cosine similarity (0–1) between the meaning of your query and the passage. "
                "Passages below the similarity threshold are dropped.",
    "hybrid": "Reciprocal Rank Fusion: each passage earns 1/(60 + rank) from the keyword list "
              "and from the semantic list. Ranking well in both lists scores highest.",
}


@dataclass
class SearchFilters:
    department: str | None = None
    doc_type: str | None = None
    source: str | None = None

    def items(self) -> list[tuple[str, str]]:
        return [(k, v) for k, v in (("department", self.department),
                                    ("doc_type", self.doc_type), ("source", self.source)) if v]


def query_terms(q: str) -> list[str]:
    seen: list[str] = []
    for w in _WORD.findall(q.lower()):
        if w not in _STOP and len(w) > 1 and w not in seen:
            seen.append(w)
    return seen


def fts_match(terms: list[str]) -> str | None:
    """Build a safe FTS5 query: every term quoted (so user input can't inject FTS syntax),
    OR-ed for recall; BM25 rewards passages matching more of them."""
    return " OR ".join(f'"{t}"' for t in terms) if terms else None


def highlight_stems(terms: list[str]) -> list[str]:
    """Prefixes the UI highlights, so 'employees' also lights up 'employee'."""
    return [t if len(t) <= 4 else t[: max(4, len(t) - 2)] for t in terms]


def plain(text: str) -> str:
    """Drop Markdown emphasis/heading/table syntax so excerpts read as prose."""
    text = re.sub(r"\*\*|__|`", "", text)
    text = re.sub(r"(?m)^#{1,6}\s*", "", text)
    text = re.sub(r"(?m)^\|?[-| :]+\|?$", "", text)  # table separator rows
    return re.sub(r"\n{2,}", "\n", text).strip()


def make_excerpt(text: str, stems: list[str], width: int = 320) -> str:
    text = plain(text)
    lower = text.lower()
    hits = [i for s in stems if (i := lower.find(s)) >= 0]
    if not hits or len(text) <= width:
        return text if len(text) <= width else text[:width].rsplit(" ", 1)[0] + " …"
    start = max(0, min(hits) - width // 3)
    if start:
        start = text.find(" ", start) + 1
    end = min(len(text), start + width)
    if end < len(text):
        end = text.rfind(" ", start, end)
    return ("… " if start else "") + text[start:end].strip() + (" …" if end < len(text) else "")


class SearchService:
    def __init__(self, repo: Repository, embeddings: EmbeddingProvider, store: VectorStore,
                 threshold: float | None = None):
        self.repo = repo
        self.embeddings = embeddings
        self.store = store
        self.threshold = embeddings.default_threshold if threshold is None else threshold

    # ---- access-control helpers ---------------------------------------------------
    @staticmethod
    def _access_sql(persona: Persona) -> tuple[str, list]:
        if persona.can_view_confidential:
            return "", []
        marks = ",".join("?" * len(persona.departments))
        return (f" AND (d.sensitivity = 'company' OR (d.sensitivity = 'department' "
                f"AND d.department IN ({marks})))", list(persona.departments))

    @staticmethod
    def _filter_sql(f: SearchFilters) -> tuple[str, list]:
        sql = "".join(f" AND d.{k} = ?" for k, _ in f.items())
        return sql, [v for _, v in f.items()]

    @staticmethod
    def _chroma_where(persona: Persona | None, f: SearchFilters) -> dict | None:
        clauses = [{k: v} for k, v in f.items()]
        if persona is not None and (pf := vector_filter(persona)):
            clauses.append(pf)
        if not clauses:
            return None
        return clauses[0] if len(clauses) == 1 else {"$and": clauses}

    # ---- the two retrievers ---------------------------------------------------------
    @staticmethod
    def _top_docs(doc_ids: list[str], limit: int) -> list[str]:
        return list(dict.fromkeys(doc_ids))[:limit]

    def _keyword(self, match: str | None, persona: Persona, f: SearchFilters,
                 n: int, limit: int) -> tuple[list[dict], set[str]]:
        if not match:
            return [], set()
        a_sql, a_par = self._access_sql(persona)
        f_sql, f_par = self._filter_sql(f)
        rows = [r for r in self.repo.keyword_search(match, a_sql + f_sql, a_par + f_par, n)
                if can_access(persona, r)]
        blocked: set[str] = set()
        if a_sql:  # count (only) restricted docs that would have made the top results
            unrestricted = self.repo.keyword_search(match, f_sql, f_par, n)
            meta = {r["document_id"]: r for r in unrestricted}
            blocked = {d for d in self._top_docs([r["document_id"] for r in unrestricted], limit)
                       if not can_access(persona, meta[d])}
        return rows, blocked

    def _semantic(self, q: str, persona: Persona, f: SearchFilters,
                  n: int, limit: int) -> tuple[list[dict], set[str]]:
        vec = self.embeddings.embed([q])[0]
        hits = self.store.query(vec, n, where=self._chroma_where(persona, f))
        rows = [{"chunk_id": h.id, "document_id": h.metadata["document_id"],
                 "chunk_index": h.metadata.get("chunk_index"), "heading": h.metadata.get("heading"),
                 "text": h.text, "similarity": h.similarity, **{k: h.metadata.get(k) for k in (
                     "title", "department", "doc_type", "source", "sensitivity")}}
                for h in hits if h.similarity >= self.threshold and can_access(persona, h.metadata)]
        blocked: set[str] = set()
        if vector_filter(persona) is not None:
            unrestricted = [h for h in self.store.query(vec, n, where=self._chroma_where(None, f))
                            if h.similarity >= self.threshold]
            meta = {h.metadata["document_id"]: h.metadata for h in unrestricted}
            blocked = {d for d in self._top_docs([h.metadata["document_id"] for h in unrestricted],
                                                 limit) if not can_access(persona, meta[d])}
        return rows, blocked

    # ---- public API -----------------------------------------------------------------
    def keyword_chunks(self, q: str, persona: Persona, n: int) -> tuple[list[dict], int]:
        """Top-n permitted chunks by BM25 (for the Playground's keyword/hybrid RAG), plus the
        number of restricted documents that would otherwise have ranked in the top n."""
        rows, blocked = self._keyword(fts_match(query_terms(q)), persona, SearchFilters(), n, n)
        return rows[:n], len(blocked)

    def search(self, q: str, persona: Persona, mode: str = "hybrid",
               filters: SearchFilters | None = None, limit: int = 10) -> dict:
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}")
        t0 = time.perf_counter()
        f = filters or SearchFilters()
        terms = query_terms(q)
        n = max(limit * 3, 20)  # over-fetch chunks; we return one result per document

        kw, kw_blocked = self._keyword(fts_match(terms), persona, f, n, limit) \
            if mode in ("keyword", "hybrid") else ([], set())
        sem, sem_blocked = self._semantic(q, persona, f, n, limit) \
            if mode in ("semantic", "hybrid") else ([], set())

        kw_rank = {r["chunk_id"]: i for i, r in enumerate(kw, 1)}
        sem_rank = {r["chunk_id"]: i for i, r in enumerate(sem, 1)}
        # Merge both lists by chunk: a chunk found by both keeps bm25 *and* similarity.
        by_id: dict[str, dict] = {r["chunk_id"]: dict(r) for r in sem}
        for r in kw:
            by_id.setdefault(r["chunk_id"], {}).update(r)

        def score(cid: str) -> float:
            if mode == "keyword":
                return by_id[cid]["bm25"]
            if mode == "semantic":
                return by_id[cid]["similarity"]
            return sum(1 / (RRF_K + r[cid]) for r in (kw_rank, sem_rank) if cid in r)

        ranked = sorted(by_id, key=score, reverse=True)
        docs = {d["id"]: d for d in self.repo.list_documents()}
        stems = highlight_stems(terms)
        results, seen = [], {}
        for cid in ranked:
            r = by_id[cid]
            did = r["document_id"]
            if did in seen:
                results[seen[did]]["more_passages"] += 1
                continue
            seen[did] = len(results)
            results.append({
                "document_id": did, "chunk_id": cid, "chunk_index": r.get("chunk_index"),
                "title": r.get("title"), "heading": r.get("heading"),
                "department": r.get("department"), "doc_type": r.get("doc_type"),
                "source": r.get("source"), "sensitivity": r.get("sensitivity"),
                "doc_date": docs.get(did, {}).get("doc_date"),
                "excerpt": make_excerpt(r["text"], stems), "passage": r["text"],
                "score": round(score(cid), 5), "bm25": round(r["bm25"], 3) if "bm25" in r else None,
                "similarity": r.get("similarity"),
                "keyword_rank": kw_rank.get(cid), "semantic_rank": sem_rank.get(cid),
                "more_passages": 0,
            })
        return {
            "query": q, "mode": mode, "terms": terms, "highlight": stems,
            "results": results[:limit], "total_results": len(results),
            "blocked_count": len(kw_blocked | sem_blocked), "threshold": self.threshold,
            "explanation": EXPLANATIONS[mode],
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
        }
