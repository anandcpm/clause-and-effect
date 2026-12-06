"""Observability: aggregate the per-request metrics in `ai_requests` for the dashboard.

Every Assistant, Playground and Eval request logs one row: tokens, cost, latency per stage,
chunks retrieved/withheld and whether the answer was refused. No question, answer or document
text is stored in that table, so the dashboard is safe to show to any operator.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone

from app.db.repository import Repository


def percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    s = sorted(values)
    k = (len(s) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(s) - 1)
    return round(s[lo] + (s[hi] - s[lo]) * (k - lo), 1)


def _group(rows: list[dict], key: str) -> list[dict]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        groups[r.get(key) or "unknown"].append(r)
    out = [{"key": k, "requests": len(v), "cost_usd": round(sum(r["cost_usd"] or 0 for r in v), 6),
            "tokens": sum((r["prompt_tokens"] or 0) + (r["completion_tokens"] or 0) for r in v),
            "p50_ms": percentile([r["total_ms"] or 0 for r in v], 0.5)} for k, v in groups.items()]
    return sorted(out, key=lambda g: -g["requests"])


def overview(repo: Repository, days: int = 7) -> dict:
    now = datetime.now(timezone.utc)
    start = (now - timedelta(days=days - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
    rows = repo.requests_since(start.isoformat(timespec="seconds"))
    n = len(rows)
    total_ms = [r["total_ms"] or 0 for r in rows]

    by_day = []
    for i in range(days):
        day = (start + timedelta(days=i)).date().isoformat()
        d = [r for r in rows if r["created_at"][:10] == day]
        ms = [r["total_ms"] or 0 for r in d]
        by_day.append({"date": day, "requests": len(d),
                       "cost_usd": round(sum(r["cost_usd"] or 0 for r in d), 6),
                       "tokens": sum((r["prompt_tokens"] or 0) + (r["completion_tokens"] or 0)
                                     for r in d),
                       "p50_ms": percentile(ms, 0.5), "p95_ms": percentile(ms, 0.95)})

    def avg(col: str) -> float | None:
        vals = [r[col] for r in rows if r[col] is not None]
        return round(sum(vals) / len(vals), 1) if vals else None

    sims = [r["top_similarity"] for r in rows if r["top_similarity"] is not None]
    fb = repo.feedback_since(start.isoformat(timespec="seconds"))
    recent_cols = ("created_at", "kind", "persona", "llm_provider", "llm_model", "retrieval_mode",
                   "prompt_tokens", "completion_tokens", "embedding_tokens", "tokens_estimated",
                   "cost_usd", "retrieval_ms", "llm_ms", "total_ms", "chunks_retrieved",
                   "chunks_blocked", "top_similarity", "insufficient_evidence")
    return {
        "days": days, "since": start.isoformat(timespec="seconds"),
        "totals": {
            "requests": n,
            "prompt_tokens": sum(r["prompt_tokens"] or 0 for r in rows),
            "completion_tokens": sum(r["completion_tokens"] or 0 for r in rows),
            "embedding_tokens": sum(r["embedding_tokens"] or 0 for r in rows),
            "cost_usd": round(sum(r["cost_usd"] or 0 for r in rows), 6),
            "avg_cost_usd": round(sum(r["cost_usd"] or 0 for r in rows) / n, 6) if n else 0,
            "p50_ms": percentile(total_ms, 0.5), "p95_ms": percentile(total_ms, 0.95),
            "avg_retrieval_ms": avg("retrieval_ms"), "avg_llm_ms": avg("llm_ms"),
            "insufficient_rate": round(sum(r["insufficient_evidence"] or 0 for r in rows) / n, 3)
            if n else 0,
            "blocked_rate": round(sum(1 for r in rows if (r["chunks_blocked"] or 0) > 0) / n, 3)
            if n else 0,
            "avg_top_similarity": round(sum(sims) / len(sims), 3) if sims else None,
            "estimated_share": round(sum(r["tokens_estimated"] or 0 for r in rows) / n, 3)
            if n else 0,
        },
        "feedback": fb,
        "by_day": by_day,
        "by_kind": _group(rows, "kind"),
        "by_persona": _group(rows, "persona"),
        "by_model": _group(rows, "llm_model"),
        "recent": [{k: r.get(k) for k in recent_cols} for r in reversed(rows[-30:])],
    }
