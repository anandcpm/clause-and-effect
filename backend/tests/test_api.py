import json

H_REP = {"X-Persona": "sales_rep"}
H_EXEC = {"X-Persona": "executive"}


def _sse(text: str) -> list[tuple[str, dict]]:
    out = []
    for block in text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        out.append((lines["event"], json.loads(lines["data"])))
    return out


def test_health(client):
    h = client.get("/api/health").json()
    assert h["status"] == "ok" and h["offline_mode"] is True and h["documents"] >= 40
    assert "openai_api_key" not in json.dumps(h).lower()


def test_documents_filtered_by_persona(client):
    rep = client.get("/api/documents", headers=H_REP).json()
    exe = client.get("/api/documents", headers=H_EXEC).json()
    assert rep["hidden_count"] > 0 and exe["hidden_count"] == 0
    assert all(d["sensitivity"] != "confidential" for d in rep["documents"])
    assert "content" not in rep["documents"][0]


def test_confidential_document_forbidden(client):
    doc = "seed_finance-q3-2026-financial-summary"
    assert client.get(f"/api/documents/{doc}", headers=H_REP).status_code == 403
    assert client.get(f"/api/documents/{doc}", headers=H_EXEC).status_code == 200


def test_upload_index_delete(client):
    files = {"file": ("widget-faq.md", b"# Widget FAQ\n\nThe purple widget ships in 9 days.")}
    data = {"department": "Engineering", "doc_type": "FAQ", "sensitivity": "company"}
    r = client.post("/api/documents", files=files, data=data, headers=H_EXEC)
    assert r.status_code == 202
    doc_id = r.json()["id"]
    doc = client.get(f"/api/documents/{doc_id}", headers=H_EXEC).json()
    assert doc["status"] == "indexed" and doc["chunk_count"] >= 1
    assert client.delete(f"/api/documents/{doc_id}", headers=H_EXEC).status_code == 204
    assert client.get(f"/api/documents/{doc_id}", headers=H_EXEC).status_code == 404


def test_upload_rejects_unsupported(client):
    files = {"file": ("x.exe", b"MZ")}
    r = client.post("/api/documents", files=files, data={"department": "Sales"}, headers=H_EXEC)
    assert r.status_code == 415


def test_chat_stream_sse(client):
    r = client.post("/api/chat/stream", json={"question": "What is our refund policy?"},
                    headers=H_REP)
    events = _sse(r.text)
    assert events[0][0] == "conversation" and events[-1][0] == "done"
    conv_id = events[0][1]["conversation_id"]
    assert any(c["id"] == conv_id for c in client.get("/api/conversations", headers=H_REP).json())
    # Conversations are private to the persona that created them.
    assert client.get(f"/api/conversations/{conv_id}", headers=H_EXEC).status_code == 404


def test_feedback(client):
    assert client.post("/api/feedback", json={"message_id": "m_x", "rating": 1}).status_code == 201
