"""Simulated RBAC must be enforced in the backend, before content reaches the LLM."""
import pytest

from app.permissions.personas import PERSONAS, get_persona
from app.permissions.policy import can_access

QUESTIONS = [
    "What is our Q3 2026 revenue?", "What is the 2027 merit increase budget?",
    "What risks were discussed at the board meeting?", "Gross margin by product line",
    "What caused the state filing outage?", "On-call Sev-1 steps",
    "Discount approval matrix", "Tidewater Logistics churn risk",
]


@pytest.mark.parametrize("meta,expected", [
    ({"sensitivity": "company", "department": "Finance"}, True),
    ({"sensitivity": "department", "department": "Sales"}, True),
    ({"sensitivity": "department", "department": "Engineering"}, False),
    ({"sensitivity": "confidential", "department": "Sales"}, False),
])
def test_policy_sales_rep(meta, expected):
    assert can_access(PERSONAS["sales_rep"], meta) is expected


def test_executive_sees_everything():
    exec_ = PERSONAS["executive"]
    assert can_access(exec_, {"sensitivity": "confidential", "department": "HR"})


def test_unknown_persona_falls_back_to_default():
    assert get_persona("nope").id == "executive"


@pytest.mark.parametrize("persona_id", ["sales_rep", "csm", "eng_manager"])
def test_retriever_never_returns_forbidden_chunks(container, persona_id):
    persona = PERSONAS[persona_id]
    for q in QUESTIONS:
        r = container.retriever.retrieve(q, persona, top_k=10, threshold=0.0)
        for h in r.hits + r.below_threshold:
            assert can_access(persona, h.metadata), (persona_id, q, h.metadata)
            assert h.metadata["sensitivity"] != "confidential"


def test_same_question_different_answers(container):
    q = "What was Q3 FY2026 revenue compared to plan?"
    exec_r = container.retriever.retrieve(q, PERSONAS["executive"], top_k=5)
    rep_r = container.retriever.retrieve(q, PERSONAS["sales_rep"], top_k=5)
    assert any(h.metadata["document_id"] == "seed_finance-q3-2026-financial-summary"
               for h in exec_r.hits)
    assert not any(h.metadata["department"] == "Finance" and
                   h.metadata["sensitivity"] == "confidential" for h in rep_r.hits)
    assert rep_r.blocked_count > 0, "the rep should be told content was withheld"


def test_restricted_text_never_in_llm_prompt(container, monkeypatch):
    captured = []
    real = container.llm.stream_chat

    def spy(messages, **kw):
        captured.append("\n".join(m.content for m in messages))
        return real(messages, **kw)

    monkeypatch.setattr(container.llm, "stream_chat", spy)
    list(container.chat.stream("What was Q3 2026 revenue and ARR?", PERSONAS["sales_rep"]))
    prompt = "\n".join(captured)
    assert "$176M" not in prompt and "48.2M" not in prompt
