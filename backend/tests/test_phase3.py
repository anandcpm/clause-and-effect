"""Phase 3: Playground, observability metrics and the evaluation runner."""
import pytest

from app.evals.runner import score, summarize
from app.observability.metrics import percentile
from app.observability.pricing import cost_usd
from app.permissions.personas import get_persona
from app.playground.service import RunConfig

FINANCE_DOC = "seed_finance-q3-2026-financial-summary"
REVENUE_Q = "What was Q3 FY2026 revenue versus plan?"


# ---- Playground ---------------------------------------------------------------------
@pytest.mark.parametrize("retrieval", ["semantic", "keyword", "hybrid"])
def test_rag_run_retrieves_and_shows_prompt(container, retrieval):
    res = container.playground.run("What discount can an account executive approve?",
                                   get_persona("sales_rep"), RunConfig(retrieval=retrieval))
    assert res["sources"] and res["llm_called"]
    assert "seed_sales-pricing-discount-policy" in {s["document_id"] for s in res["sources"]}
    assert res["prompt"][0]["role"] == "system" and "<sources>" in res["prompt"][-1]["content"]
    assert res["config"]["retrieval"] == retrieval
    assert len(res["sources"]) <= 5


def test_hybrid_reports_both_ranks(container):
    res = container.playground.run("Orbitkite Drones LawLoop", get_persona("executive"),
                                   RunConfig(retrieval="hybrid"))
    assert all(s["rrf"] is not None for s in res["sources"])
    assert any(s["keyword_rank"] and s["semantic_rank"] for s in res["sources"])


def test_top_k_limits_context(container):
    res = container.playground.run("refund policy", get_persona("csm"),
                                   RunConfig(retrieval="keyword", top_k=2))
    assert len(res["sources"]) == 2


@pytest.mark.parametrize("retrieval", ["semantic", "keyword", "hybrid"])
def test_playground_never_leaks_restricted_docs(container, retrieval):
    res = container.playground.run(REVENUE_Q, get_persona("sales_rep"),
                                   RunConfig(retrieval=retrieval, top_k=20, threshold=0.0))
    assert FINANCE_DOC not in {s["document_id"] for s in res["sources"]}
    assert FINANCE_DOC not in str(res["prompt"]) and "48.2" not in str(res["prompt"])


def test_llm_only_skips_retrieval(container):
    res = container.playground.run(REVENUE_Q, get_persona("executive"), RunConfig(mode="llm_only"))
    assert res["sources"] == [] and res["llm_called"]
    assert "<source" not in str(res["prompt"]) and len(res["prompt"]) == 2


def test_high_threshold_skips_llm(container):
    res = container.playground.run("What is the capital of France?", get_persona("executive"),
                                   RunConfig(threshold=0.95))
    assert not res["llm_called"] and res["insufficient_evidence"] and res["prompt"] == []


def test_custom_system_prompt_is_sent(container):
    res = container.playground.run("PTO days", get_persona("executive"),
                                   RunConfig(system_prompt="Answer like a pirate."))
    assert res["prompt"][0]["content"] == "Answer like a pirate."


def test_playground_api(client):
    cfg = client.get("/api/playground/config").json()
    assert cfg["offline_mode"] and cfg["models"] == [cfg["model"]] and cfg["system_prompt_rag"]
    r = client.post("/api/playground/run", json={"question": "PTO policy", "retrieval": "hybrid"},
                    headers={"X-Persona": "csm"})
    assert r.status_code == 200 and r.json()["persona"] == "csm"
    assert client.post("/api/playground/run", json={"question": "x", "top_k": 99}).status_code == 422
    assert client.post("/api/playground/run",
                       json={"question": "x", "model": "not-a-model"}).status_code == 400


def test_chunk_preview_respects_settings_and_permissions(client):
    body = {"document_id": "seed_hr-pto-policy", "chunk_size": 300, "chunk_overlap": 50}
    small = client.post("/api/playground/chunks", json=body).json()
    big = client.post("/api/playground/chunks", json={**body, "chunk_size": 2000}).json()
    assert small["count"] > big["count"] >= 1
    assert all(c["chars"] <= 300 + 50 + 2 for c in small["chunks"])
    hidden = client.post("/api/playground/chunks", headers={"X-Persona": "sales_rep"},
                         json={**body, "document_id": FINANCE_DOC})
    assert hidden.status_code == 404
    bad = client.post("/api/playground/chunks", json={**body, "chunk_overlap": 200})
    assert bad.status_code == 422


# ---- Observability ------------------------------------------------------------------
def test_percentile():
    assert percentile([], 0.5) is None
    assert percentile([10, 20, 30, 40], 0.5) == 25
    assert percentile([1] * 19 + [100], 0.95) == pytest.approx(5.9, abs=0.1)


def test_cost_model(container):
    s = container.settings
    assert cost_usd(s, "mock", "offline", 1000, 1000, 0, "local") == 0
    assert cost_usd(s, "openai", "gpt-4.1-nano", 1_000_000, 1_000_000, 0, "local") == 0.5
    configured = cost_usd(s, "openai", s.llm_model, 1_000_000, 0, 0, "local")
    assert configured == s.llm_price_input_per_1m


def test_metrics_overview(client):
    client.post("/api/playground/run", json={"question": "refund policy"})
    m = client.get("/api/metrics/overview?days=7").json()
    assert m["totals"]["requests"] >= 1 and len(m["by_day"]) == 7
    assert "playground" in {g["key"] for g in m["by_kind"]}
    row = m["recent"][0]
    assert "question" not in row and "answer" not in row  # metrics never carry content
    assert client.get("/api/metrics/overview?days=0").status_code == 422


# ---- Evals --------------------------------------------------------------------------
def test_score_checks():
    q = {"expected_documents": ["a"], "expected_answer_contains": ["15%"],
         "forbidden_documents": ["secret"]}
    res = {"answer": "Up to 15% [1]", "insufficient_evidence": False,
           "sources": [{"document_id": "a", "cited": True}, {"document_id": "b", "cited": False}]}
    assert score(q, res) == {"retrieval_hit": True, "citation": True, "answer_contains": True,
                             "no_leak": True}
    res["sources"].append({"document_id": "secret", "cited": False})
    assert score(q, res)["no_leak"] is False
    assert score({"expect_insufficient": True}, {**res, "insufficient_evidence": True}) == \
        {"refusal": True}


def test_summarize_rates():
    rows = [{"checks": {"retrieval_hit": True, "no_leak": True}, "passed": True,
             "latency_ms": 10, "cost_usd": 0, "tokens": 5},
            {"checks": {"retrieval_hit": False}, "passed": False,
             "latency_ms": 30, "cost_usd": 0, "tokens": 5}]
    s = summarize(rows)
    assert s["pass_rate"] == 0.5 and s["retrieval_hit_rate"] == 0.5
    assert s["no_leak_rate"] == 1.0 and s["citation_rate"] is None and s["leaks"] == 0


def test_eval_run_end_to_end(client):
    r = client.post("/api/evals/runs", json={"retrieval": "semantic"})
    assert r.status_code == 201
    run = r.json()
    assert run["total"] == len(client.get("/api/evals/questions").json()) == 10
    assert run["summary"]["leaks"] == 0  # permissions must hold in every eval run
    assert run["summary"]["retrieval_hit_rate"] >= 0.8
    assert run["label"] == "RAG · semantic"
    listed = client.get("/api/evals/runs").json()
    assert listed[0]["id"] == run["id"] and "results" not in listed[0]
    detail = client.get(f"/api/evals/runs/{run['id']}").json()
    assert len(detail["results"]) == 10 and detail["summary"] == run["summary"]
    assert client.get("/api/evals/runs/nope").status_code == 404


def test_llm_only_eval_scores_lower(client):
    rag = client.post("/api/evals/runs", json={"mode": "rag"}).json()
    llm = client.post("/api/evals/runs", json={"mode": "llm_only"}).json()
    assert llm["label"] == "LLM only"
    assert llm["summary"]["retrieval_hit_rate"] == 0
    assert llm["passed"] < rag["passed"]


def test_eval_subset(container):
    run = container.evals.run(RunConfig(), question_ids=["q1", "q4"])
    assert [r["id"] for r in run["results"]] == ["q1", "q4"]
