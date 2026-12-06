"""Shared (cloud) deployment: password gate, per-visitor privacy, rate limits, spend cap."""
import pytest

from app.core import access
from app.core.config import Settings, get_settings
from app.main import app
from app.permissions.personas import get_persona
from app.providers.llm.budget import BudgetedLLM
from app.providers.llm.mock_provider import MockProvider

ASK = {"question": "How many PTO days do employees get?"}


@pytest.fixture
def settings_override(client):
    """Swap the gate's settings for one test; the container (data) is unchanged."""
    def apply(**kw):
        app.dependency_overrides[get_settings] = lambda: Settings(**kw)
        access.limiter.reset()
    yield apply
    app.dependency_overrides.pop(get_settings, None)
    access.limiter.reset()
    client.cookies.clear()


def test_open_by_default(client):
    assert client.get("/api/auth/status").json() == {"required": False, "authenticated": True}
    assert client.get("/api/personas").status_code == 200


def test_password_gate(client, settings_override):
    settings_override(access_password="open-sesame")
    assert client.get("/api/personas").status_code == 401
    assert client.get("/api/healthz").status_code == 200  # host probe stays open
    assert client.get("/api/auth/status").json()["authenticated"] is False
    assert client.post("/api/auth/login", json={"password": "nope"}).status_code == 401
    r = client.post("/api/auth/login", json={"password": "open-sesame"})
    assert r.status_code == 200 and "httponly" in r.headers["set-cookie"].lower()
    assert client.get("/api/personas").status_code == 200
    assert client.get("/api/auth/status").json()["authenticated"] is True
    client.post("/api/auth/logout")
    client.cookies.clear()
    assert client.get("/api/personas").status_code == 401


def test_tampered_or_expired_token_rejected():
    s = Settings(access_password="pw", session_days=7)
    token = access.make_token(s, "abc123")
    assert access.read_token(s, token) == "abc123"
    visitor, exp, sig = token.split(".")
    assert access.read_token(s, f"someone.{exp}.{sig}") is None
    assert access.read_token(s, f"{visitor}.{int(exp) + 999}.{sig}") is None
    assert access.read_token(Settings(access_password="other"), token) is None
    assert access.read_token(Settings(access_password="pw", session_days=-1),
                             access.make_token(Settings(access_password="pw", session_days=-1))
                             ) is None


def test_login_attempts_are_limited(client, settings_override):
    settings_override(access_password="pw")
    codes = [client.post("/api/auth/login", json={"password": "x"}).status_code
             for _ in range(access.LOGIN_ATTEMPTS + 1)]
    assert codes[-1] == 429 and set(codes[:-1]) == {401}


def test_successful_sign_ins_do_not_count_toward_the_lockout(client, settings_override):
    settings_override(access_password="pw")
    for _ in range(access.LOGIN_ATTEMPTS + 2):
        assert client.post("/api/auth/login", json={"password": "pw"}).status_code == 200
    assert client.post("/api/auth/login", json={"password": "x"}).status_code == 401


def test_conversations_are_private_per_visitor(container):
    rep = get_persona("executive")
    list(container.chat.stream("How many PTO days do employees get?", rep, owner="alice"))
    alice = container.repo.list_conversations(rep.id, "alice")
    assert alice and not any(c["id"] == alice[0]["id"]
                             for c in container.repo.list_conversations(rep.id, "bob"))
    # Bob cannot continue Alice's conversation: he gets a new one instead.
    done = list(container.chat.stream("And sick leave?", rep, alice[0]["id"], owner="bob"))
    assert done[0].data["conversation_id"] != alice[0]["id"]


def test_rate_limit_on_llm_routes(client, settings_override):
    settings_override(rate_limit_per_minute=2)
    h = {"X-Persona": "executive"}
    codes = [client.post("/api/playground/run", json=ASK, headers=h).status_code
             for _ in range(3)]
    assert codes == [200, 200, 429]
    assert client.get("/api/personas").status_code == 200  # non-LLM routes are not limited


def test_rate_limiter_windows():
    lim = access.RateLimiter()
    assert lim.allow("k", 5, [(5, 60)]) is None
    assert lim.allow("k", 1, [(5, 60)]) is not None
    assert lim.allow("other", 1, [(5, 60)]) is None
    assert lim.allow("k2", 1, [(0, 60)]) is None  # 0 means no limit


def test_budget_falls_back_to_offline_mode():
    class Fake(MockProvider):
        name = "openai"

    spent = {"usd": 0.0}
    llm = BudgetedLLM(Fake("gpt-test", delay=0), MockProvider(delay=0), 1.0, lambda: spent["usd"])
    assert (llm.name, llm.model) == ("openai", "gpt-test")
    spent["usd"] = 1.0
    assert llm.name == "mock" and llm.over_budget


def test_cost_today(container):
    before = container.repo.cost_today()
    container.repo.log_request({"persona": "executive", "cost_usd": 0.25, "kind": "chat"})
    assert container.repo.cost_today() == pytest.approx(before + 0.25)


def test_read_only_knowledge_hub(client, container):
    container.settings.allow_document_changes = False
    try:
        doc = container.repo.list_documents()[0]["id"]
        r = client.delete(f"/api/documents/{doc}", headers={"X-Persona": "executive"})
        assert r.status_code == 403
        assert client.get("/api/health").json()["document_changes"] is False
    finally:
        container.settings.allow_document_changes = True
