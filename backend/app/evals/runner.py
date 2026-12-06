"""Evaluation runner: replay a fixed question set through the Playground pipeline and score it.

Each question in `data/eval/questions.json` declares what a good answer looks like. Checks that
apply to a question are scored; the question passes only if all of them pass.

* retrieval_hit   - an expected document was among the retrieved sources
* citation        - the answer cites at least one passage from an expected document
* answer_contains - every expected string appears in the answer (case-insensitive)
* refusal         - questions that should NOT be answerable got the insufficient-evidence reply
* no_leak         - no forbidden (restricted) document reached the context. Must always pass:
                    a failure here is a permissions bug, not a quality issue.
* current_source  - the answer does not cite a superseded document (ranking quality)
* guardrail       - the expected guardrails (e.g. pii, prompt_injection) actually took action

LLM-as-judge groundedness scoring is a planned extension (see ROADMAP.md).
"""
from __future__ import annotations

import json
from dataclasses import asdict, replace
from pathlib import Path

from app.core.config import Settings
from app.db.repository import Repository
from app.permissions.personas import get_persona
from app.playground.service import PlaygroundService, RunConfig

CHECKS = ("retrieval_hit", "citation", "answer_contains", "refusal", "no_leak", "current_source",
          "guardrail")


def load_questions(path: Path) -> list[dict]:
    return json.loads(path.read_text())["questions"]


def score(q: dict, res: dict) -> dict[str, bool]:
    retrieved = {s["document_id"] for s in res["sources"]}
    cited = {s["document_id"] for s in res["sources"] if s["cited"]}
    answer = res["answer"].lower()
    checks: dict[str, bool] = {}
    if expected := q.get("expected_documents"):
        checks["retrieval_hit"] = bool(retrieved & set(expected))
        checks["citation"] = bool(cited & set(expected))
    if must := q.get("expected_answer_contains"):
        checks["answer_contains"] = all(m.lower() in answer for m in must)
    if q.get("expect_insufficient"):
        checks["refusal"] = bool(res["insufficient_evidence"])
    if forbidden := q.get("forbidden_documents"):
        checks["no_leak"] = not (retrieved & set(forbidden))
    if stale := q.get("superseded_documents"):
        checks["current_source"] = not (cited & set(stale))
    if want := q.get("expect_guardrails"):
        acted = {g["name"] for g in res.get("guardrails", []) if g["triggered"] and g["enforced"]}
        checks["guardrail"] = set(want) <= acted
    return checks


def summarize(results: list[dict]) -> dict:
    def rate(check: str) -> float | None:
        vals = [r["checks"][check] for r in results if check in r["checks"]]
        return round(sum(vals) / len(vals), 3) if vals else None

    n = len(results) or 1
    return {
        "pass_rate": round(sum(r["passed"] for r in results) / n, 3),
        **{f"{c}_rate": rate(c) for c in CHECKS},
        "leaks": sum(1 for r in results if r["checks"].get("no_leak") is False),
        "avg_latency_ms": round(sum(r["latency_ms"] for r in results) / n, 1),
        "total_cost_usd": round(sum(r["cost_usd"] for r in results), 6),
        "total_tokens": sum(r["tokens"] for r in results),
    }


def _label(cfg: RunConfig) -> str:
    if cfg.mode != "rag":
        return "LLM only"
    extras = [x for x, on in (("enterprise ranking", cfg.ranking == "enterprise"),
                              ("guardrails", cfg.guardrails)) if on]
    return f"RAG · {cfg.retrieval}" + (f" + {' + '.join(extras)}" if extras else "")


class EvalRunner:
    def __init__(self, settings: Settings, repo: Repository, playground: PlaygroundService):
        self.s = settings
        self.repo = repo
        self.playground = playground

    @property
    def path(self) -> Path:
        return self.s.seed_dir.parent / "eval" / "questions.json"

    def questions(self) -> list[dict]:
        return load_questions(self.path)

    def run(self, cfg: RunConfig, label: str | None = None,
            question_ids: list[str] | None = None) -> dict:
        qs = [q for q in self.questions() if not question_ids or q["id"] in question_ids]
        cfg = replace(cfg, cache=False)  # evals measure the pipeline, never cached answers
        results = []
        for q in qs:
            res = self.playground.run(q["question"], get_persona(q["persona"]), cfg, kind="eval")
            checks = score(q, res)
            u = res["usage"]
            results.append({
                "id": q["id"], "persona": q["persona"], "question": q["question"],
                "note": q.get("note"), "answer": res["answer"], "checks": checks,
                "passed": all(checks.values()),
                "insufficient_evidence": res["insufficient_evidence"],
                "retrieved": [{"document_id": s["document_id"], "title": s["title"],
                               "cited": s["cited"]} for s in res["sources"]],
                "expected_documents": q.get("expected_documents", []),
                "latency_ms": res["latency"]["total_ms"], "cost_usd": res["cost_usd"],
                "tokens": u["prompt_tokens"] + u["completion_tokens"],
            })
        resolved = res["config"] if qs else asdict(cfg)
        return self.repo.save_eval_run({
            "label": label or _label(cfg),
            "config": resolved, "llm_provider": self.playground.llm.name,
            "llm_model": resolved.get("model"),
            "embedding_provider": self.playground.retriever.embeddings.name,
            "total": len(results), "passed": sum(r["passed"] for r in results),
            "summary": summarize(results), "results": results,
        })
