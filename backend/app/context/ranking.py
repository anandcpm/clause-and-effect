"""Enterprise ranking: re-rank retrieved passages with signals a vector index does not have.

Similarity says "this passage is about your question". It cannot say "this passage is from a
policy that was replaced last June", "this is the canonical FAQ, that one is a meeting note" or
"people on your team rely on this document". Enterprise search systems blend those signals in.

    final = relevance x boost x lifecycle
    boost = 0.55 + 0.20 freshness + 0.15 authority + 0.05 engagement + 0.05 affinity   (0.55-1.0)

Lifecycle also filters: a superseded document is dropped from the context outright when its
replacement was retrieved too, so the model never sees two conflicting versions of a policy.

Relevance stays the dominant term (signals can reorder close calls, not surface off-topic text),
and lifecycle is a multiplier so a superseded document sinks even when it matches best.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date

from app.db.repository import Repository
from app.permissions.personas import Persona
from app.providers.vectorstore.base import VectorHit

WEIGHTS = {"freshness": 0.20, "authority": 0.15, "engagement": 0.05, "affinity": 0.05}
BASE_BOOST = 1 - sum(WEIGHTS.values())
HALF_LIFE_DAYS = 180
# Context budget: after ranking, passages scoring below this share of the best one are not sent.
# They rarely change the answer but always cost tokens (and can distract the model).
CONTEXT_BUDGET = 0.75

# How canonical a document type is. Policies and product docs are the source of truth;
# meeting notes and chat exports are conversation about the truth.
AUTHORITY = {
    "Internal Policy": 1.0, "Product Documentation": 0.9, "FAQ": 0.85, "Playbook": 0.85,
    "Architecture Document": 0.8, "Product Requirements": 0.75, "Onboarding Guide": 0.75,
    "Report": 0.7, "Competitive Battlecard": 0.65, "Case Study": 0.55,
    "Customer Success Story": 0.55, "Sales Win Summary": 0.55, "Meeting Notes": 0.4,
}
DEFAULT_AUTHORITY = 0.5
LIFECYCLE = {"current": 1.0, "draft": 0.5, "superseded": 0.15}


@dataclass
class Ranked:
    hit: VectorHit
    base_rank: int  # 1-based rank by relevance alone
    relevance: float  # base score normalised to 0-1 within the candidate pool
    signals: dict  # freshness / authority / engagement / affinity (0-1) and lifecycle
    score: float
    reasons: list[str]


def _parse(d: str | None) -> date | None:
    try:
        return date.fromisoformat(str(d)[:10]) if d else None
    except ValueError:
        return None


def _age_label(days: int) -> str:
    if days < 45:
        return "updated recently"
    months = round(days / 30)
    return f"{months} months older than the newest docs" if months < 18 else \
        f"{round(days / 365, 1)} years older than the newest docs"


class EnterpriseRanker:
    def __init__(self, repo: Repository):
        self.repo = repo

    def doc_info(self) -> dict[str, dict]:
        docs = {d["id"]: d for d in self.repo.list_documents()}
        views = self.repo.view_counts()
        for d in docs.values():
            d["views"] = views.get(d["id"], 0)
        return docs

    def rerank(self, hits: list[VectorHit], base_scores: list[float], persona: Persona,
               docs: dict[str, dict] | None = None) -> list[Ranked]:
        """`hits` arrive in relevance order with their base scores; returns them re-ordered."""
        if not hits:
            return []
        docs = docs if docs is not None else self.doc_info()
        # "Now" = the newest current document, so the synthetic corpus ranks the same any day.
        dates = [_parse(d.get("doc_date")) for d in docs.values()
                 if d.get("lifecycle", "current") == "current"]
        as_of = max((x for x in dates if x), default=date.today())
        top = max(base_scores) or 1.0
        max_views = max((d["views"] for d in docs.values()), default=0)
        home = persona.departments[0] if not persona.can_view_confidential else None

        out = []
        for i, (h, base) in enumerate(zip(hits, base_scores), start=1):
            d = docs.get(h.metadata.get("document_id"), {})
            reasons: list[str] = []
            doc_d = _parse(d.get("doc_date"))
            age = max(0, (as_of - doc_d).days) if doc_d else 365
            fresh = 0.5 ** (age / HALF_LIFE_DAYS)
            authority = AUTHORITY.get(d.get("doc_type") or h.metadata.get("doc_type", ""),
                                      DEFAULT_AUTHORITY)
            engagement = math.log1p(d.get("views", 0)) / math.log1p(max_views) if max_views else 0.0
            dept = d.get("department") or h.metadata.get("department")
            affinity = 1.0 if dept == home else 0.5 if dept in persona.departments and home else 0.0
            lifecycle = d.get("lifecycle") or "current"
            factor = LIFECYCLE.get(lifecycle, 1.0)

            if lifecycle == "superseded":
                newer = docs.get(d.get("superseded_by") or "", {}).get("title")
                reasons.append(f"superseded{f' by {newer}' if newer else ''}")
            elif lifecycle == "draft":
                reasons.append("draft, not yet approved")
            if age >= 270:
                reasons.append(_age_label(age))
            if authority >= 0.85 and lifecycle == "current":
                reasons.append(f"canonical source ({d.get('doc_type')})")
            elif authority <= 0.45:
                reasons.append(f"informal source ({d.get('doc_type')})")
            if affinity == 1.0:
                reasons.append(f"from your team ({dept})")
            if engagement >= 0.5:
                reasons.append(f"frequently opened ({d.get('views')} views)")

            relevance = base / top
            boost = (BASE_BOOST + WEIGHTS["freshness"] * fresh + WEIGHTS["authority"] * authority
                     + WEIGHTS["engagement"] * engagement + WEIGHTS["affinity"] * affinity)
            out.append(Ranked(
                hit=h, base_rank=i, relevance=round(relevance, 3),
                signals={"freshness": round(fresh, 3), "authority": authority,
                         "engagement": round(engagement, 3), "affinity": affinity,
                         "lifecycle": lifecycle, "age_days": age},
                score=round(relevance * boost * factor, 4), reasons=reasons))
        return sorted(out, key=lambda r: r.score, reverse=True)


def drop_superseded(ranked: list[Ranked], docs: dict[str, dict]) -> tuple[list[Ranked], list[Ranked]]:
    """Remove superseded passages whose replacement document is also in the candidate pool."""
    present = {r.hit.metadata.get("document_id") for r in ranked}
    kept, dropped = [], []
    for r in ranked:
        d = docs.get(r.hit.metadata.get("document_id"), {})
        if d.get("lifecycle") == "superseded" and d.get("superseded_by") in present:
            r.reasons = ["superseded: the current version is in the results", *r.reasons[1:]]
            dropped.append(r)
        else:
            kept.append(r)
    return kept, dropped


def apply_budget(ranked: list[Ranked], ratio: float = CONTEXT_BUDGET) -> tuple[list[Ranked], list[Ranked]]:
    """Keep passages scoring at least `ratio` x the best score; return (kept, pruned)."""
    if not ranked:
        return [], []
    floor = ranked[0].score * ratio
    kept = [r for r in ranked if r.score >= floor]
    pruned = [r for r in ranked if r.score < floor]
    for r in pruned:
        r.reasons = [f"below the context budget ({round(r.score / ranked[0].score * 100)}% of "
                     f"the best score)", *r.reasons]
    return kept, pruned
