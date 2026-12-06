"""Enterprise Search: keyword (BM25), semantic, hybrid (RRF), filters and permissions."""
import pytest

from app.permissions.personas import PERSONAS
from app.permissions.policy import can_access
from app.search.service import (SearchFilters, fts_match, highlight_stems, make_excerpt,
                                query_terms)

EXEC, REP, ENG = PERSONAS["executive"], PERSONAS["sales_rep"], PERSONAS["eng_manager"]


def ids(res):
    return [r["document_id"] for r in res["results"]]


# ---- pure helpers -------------------------------------------------------------------
def test_query_terms_drop_stopwords_and_dupes():
    assert query_terms("What is the PTO policy, the PTO?") == ["pto", "policy"]


def test_fts_match_quotes_every_term():
    assert fts_match(["near", "or"]) == '"near" OR "or"'
    assert fts_match([]) is None


def test_excerpt_centres_on_match_and_strips_markdown():
    text = "Intro words. " * 40 + "Agents can issue **refunds** up to $250." + " Tail." * 40
    ex = make_excerpt(text, highlight_stems(["refunds"]))
    assert "refunds up to $250" in ex and "**" not in ex
    assert ex.startswith("… ") and ex.endswith(" …")


# ---- modes --------------------------------------------------------------------------
def test_keyword_finds_exact_rare_term(container):
    res = container.search.search("REJECT TEST LLC", EXEC, "keyword")
    assert ids(res)[0] == "seed_eng-partner-api-reference"
    assert res["results"][0]["bm25"] > 0 and res["results"][0]["keyword_rank"] == 1


def test_keyword_stemming(container):
    res = container.search.search("employee onboarding", EXEC, "keyword")
    assert "seed_hr-new-hire-onboarding" in ids(res)


def test_semantic_scores_are_similarities_above_threshold(container):
    res = container.search.search("How many paid time off days do we get?", EXEC, "semantic")
    assert ids(res)[0] == "seed_hr-pto-policy"
    assert all(r["similarity"] >= res["threshold"] for r in res["results"])


def test_hybrid_fuses_both_lists(container):
    res = container.search.search("Why did Orbitkite choose us over LawLoop?", EXEC, "hybrid")
    top = res["results"][0]
    assert top["keyword_rank"] and top["semantic_rank"], "best hybrid hit should be in both lists"
    assert top["score"] == pytest.approx(1 / (60 + top["keyword_rank"]) + 1 / (60 + top["semantic_rank"]), abs=1e-4)


def test_one_result_per_document(container):
    res = container.search.search("refund policy subscription", EXEC, "hybrid", limit=50)
    assert len(ids(res)) == len(set(ids(res)))


def test_hostile_query_syntax_is_safe(container):
    for q in ['AND ( "OR* NEAR', "title:secret", "*", '"""']:
        for mode in ("keyword", "hybrid"):
            container.search.search(q, EXEC, mode)  # must not raise


def test_nonsense_returns_nothing(container):
    assert container.search.search("zxqv blorptastic", EXEC, "hybrid")["results"] == []


@pytest.mark.parametrize("mode", ["keyword", "semantic", "hybrid"])
def test_filters(container, mode):
    f = SearchFilters(department="Customer Support", doc_type="Internal Policy")
    res = container.search.search("refund", EXEC, mode, f)
    assert res["results"], mode
    assert all(r["department"] == "Customer Support" and r["doc_type"] == "Internal Policy"
               for r in res["results"])


# ---- permissions ----------------------------------------------------------------------
@pytest.mark.parametrize("mode", ["keyword", "semantic", "hybrid"])
@pytest.mark.parametrize("persona", [REP, ENG, PERSONAS["csm"]])
def test_search_never_returns_forbidden_documents(container, mode, persona):
    for q in ["revenue ARR gross margin", "merit budget compensation", "board risks",
              "postmortem certificate outage", "discount approval", "Tidewater churn"]:
        for r in container.search.search(q, persona, mode, limit=50)["results"]:
            assert can_access(persona, r), (persona.id, mode, q, r["title"])
            assert r["sensitivity"] != "confidential"


def test_blocked_documents_are_counted_not_shown(container):
    q = "2027 merit increase budget"
    eng = container.search.search(q, ENG, "hybrid")
    exe = container.search.search(q, EXEC, "hybrid")
    assert "seed_hr-compensation-merit-cycle-2027" in ids(exe)
    assert "seed_hr-compensation-merit-cycle-2027" not in ids(eng)
    assert eng["blocked_count"] >= 1 and exe["blocked_count"] == 0


# ---- API ------------------------------------------------------------------------------
def test_search_api(client):
    r = client.get("/api/search", params={"q": "Sev-1 on-call", "mode": "hybrid"},
                   headers={"X-Persona": "eng_manager"})
    assert r.status_code == 200
    body = r.json()
    assert body["results"][0]["document_id"] == "seed_eng-oncall-runbook"
    assert body["explanation"] and body["highlight"]
    rep = client.get("/api/search", params={"q": "Sev-1 on-call"}, headers={"X-Persona": "sales_rep"}).json()
    assert "seed_eng-oncall-runbook" not in ids(rep) and rep["blocked_count"] >= 1


def test_search_api_validates(client):
    assert client.get("/api/search", params={"q": "x", "mode": "magic"}).status_code == 422
    assert client.get("/api/search", params={"q": ""}).status_code == 422


def test_deleting_document_removes_it_from_keyword_index(client, container):
    files = {"file": ("zephyr.md", b"# Zephyrine protocol\n\nThe zephyrine protocol governs widgets.")}
    doc = client.post("/api/documents", files=files, data={"department": "Legal",
                      "sensitivity": "company"}, headers={"X-Persona": "executive"}).json()
    assert ids(container.search.search("zephyrine", EXEC, "keyword")) == [doc["id"]]
    client.delete(f"/api/documents/{doc['id']}", headers={"X-Persona": "executive"})
    assert container.search.search("zephyrine", EXEC, "keyword")["results"] == []
