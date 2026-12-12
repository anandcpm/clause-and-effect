from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from .database import Database

JSON_FIELDS = {"customers", "products", "sources", "meta"}
EVAL_JSON = ("config", "summary", "results")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_id(prefix: str = "") -> str:
    return f"{prefix}{uuid.uuid4().hex[:12]}"


def _row(r) -> dict | None:
    if r is None:
        return None
    d = dict(r)
    for k in JSON_FIELDS & d.keys():
        d[k] = json.loads(d[k] or ("{}" if k == "meta" else "[]"))
    return d


def _eval_row(r) -> dict:
    d = dict(r)
    for k in EVAL_JSON:
        if k in d:
            d[k] = json.loads(d[k])
    return d


class Repository:
    def __init__(self, db: Database):
        self.db = db

    # ---- documents ----------------------------------------------------
    def insert_document(self, doc: dict) -> dict:
        doc = {"created_at": now_iso(), "status": "pending", **doc}
        for k in ("customers", "products"):
            doc[k] = json.dumps(doc.get(k) or [])
        cols = ",".join(doc.keys())
        with self.db.connect() as c:
            c.execute(f"INSERT OR REPLACE INTO documents ({cols}) VALUES "
                      f"({','.join('?' * len(doc))})", list(doc.values()))
        return self.get_document(doc["id"])

    def update_document(self, doc_id: str, **fields) -> None:
        if not fields:
            return
        sets = ",".join(f"{k}=?" for k in fields)
        with self.db.connect() as c:
            c.execute(f"UPDATE documents SET {sets} WHERE id=?", [*fields.values(), doc_id])

    def get_document(self, doc_id: str) -> dict | None:
        with self.db.connect() as c:
            return _row(c.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone())

    def list_documents(self, include_content: bool = False) -> list[dict]:
        cols = "*" if include_content else (
            "id,title,filename,file_type,department,doc_type,source,sensitivity,client,author,doc_date,"
            "customers,products,summary,status,error,chunk_count,char_count,is_seed,lifecycle,"
            "superseded_by,created_at,indexed_at")
        with self.db.connect() as c:
            rows = c.execute(f"SELECT {cols} FROM documents ORDER BY department, title").fetchall()
        return [_row(r) for r in rows]

    def delete_document(self, doc_id: str) -> None:
        with self.db.connect() as c:
            c.execute("DELETE FROM documents WHERE id=?", (doc_id,))
            c.execute("DELETE FROM document_views WHERE document_id=?", (doc_id,))
            c.execute("DELETE FROM chunks_fts WHERE document_id=?", (doc_id,))

    def record_view(self, doc_id: str, persona: str) -> None:
        with self.db.connect() as c:
            c.execute("INSERT INTO document_views VALUES (?,?,?)", (doc_id, persona, now_iso()))

    def recent_views(self, persona: str, limit: int = 8) -> list[str]:
        with self.db.connect() as c:
            rows = c.execute(
                "SELECT document_id, MAX(viewed_at) v FROM document_views WHERE persona=? "
                "GROUP BY document_id ORDER BY v DESC LIMIT ?", (persona, limit)).fetchall()
        return [r["document_id"] for r in rows]

    def view_counts(self) -> dict[str, int]:
        """Document opens across all personas: a simple engagement signal for ranking."""
        with self.db.connect() as c:
            rows = c.execute("SELECT document_id, COUNT(*) n FROM document_views "
                             "GROUP BY document_id").fetchall()
        return {r["document_id"]: r["n"] for r in rows}

    # ---- keyword index (FTS5) ------------------------------------------------
    def replace_chunks(self, doc_id: str, title: str, chunks: list[tuple[int, str, str]]) -> None:
        """chunks = [(chunk_index, heading, text)]. Replaces the document's keyword index rows."""
        with self.db.connect() as c:
            c.execute("DELETE FROM chunks_fts WHERE document_id=?", (doc_id,))
            c.executemany(
                "INSERT INTO chunks_fts (chunk_id, document_id, chunk_index, title, heading, text) "
                "VALUES (?,?,?,?,?,?)",
                [(f"{doc_id}::{i}", doc_id, i, title, h, t) for i, h, t in chunks])

    def count_chunks(self) -> int:
        with self.db.connect() as c:
            return c.execute("SELECT COUNT(*) FROM chunks_fts").fetchone()[0]

    def keyword_search(self, match: str, access_sql: str, params: list, limit: int) -> list[dict]:
        """BM25 search joined to document metadata. Title matches weigh 3x, headings 1.5x.
        bm25() returns lower-is-better negatives; we flip the sign so higher = better."""
        sql = (
            "SELECT f.chunk_id, f.document_id, f.chunk_index, f.heading, f.text, "
            "-bm25(chunks_fts, 0, 0, 0, 3.0, 1.5, 1.0) AS bm25, "
            "d.title, d.department, d.doc_type, d.source, d.sensitivity, d.client, d.doc_date "
            "FROM chunks_fts f JOIN documents d ON d.id = f.document_id "
            f"WHERE chunks_fts MATCH ? AND d.status = 'indexed' {access_sql} "
            "ORDER BY bm25 DESC LIMIT ?"
        )
        with self.db.connect() as c:
            return [dict(r) for r in c.execute(sql, [match, *params, limit]).fetchall()]

    # ---- conversations --------------------------------------------------
    def create_conversation(self, persona: str, title: str, owner: str = "") -> dict:
        conv = {"id": new_id("c_"), "persona": persona, "title": title[:80],
                "created_at": now_iso(), "updated_at": now_iso(), "owner": owner}
        with self.db.connect() as c:
            c.execute("INSERT INTO conversations (id,persona,title,created_at,updated_at,owner) "
                      "VALUES (:id,:persona,:title,:created_at,:updated_at,:owner)", conv)
        return conv

    def get_conversation(self, conv_id: str) -> dict | None:
        with self.db.connect() as c:
            return _row(c.execute("SELECT * FROM conversations WHERE id=?", (conv_id,)).fetchone())

    def list_conversations(self, persona: str, owner: str = "") -> list[dict]:
        with self.db.connect() as c:
            rows = c.execute("SELECT * FROM conversations WHERE persona=? AND owner=? ORDER BY "
                             "updated_at DESC LIMIT 50", (persona, owner)).fetchall()
        return [_row(r) for r in rows]

    def delete_conversation(self, conv_id: str) -> None:
        with self.db.connect() as c:
            c.execute("DELETE FROM conversations WHERE id=?", (conv_id,))

    def add_message(self, conv_id: str, role: str, content: str, sources=None, meta=None) -> dict:
        msg = {"id": new_id("m_"), "conversation_id": conv_id, "role": role, "content": content,
               "sources": json.dumps(sources or []), "meta": json.dumps(meta or {}),
               "created_at": now_iso()}
        with self.db.connect() as c:
            c.execute("INSERT INTO messages VALUES (:id,:conversation_id,:role,:content,:sources,"
                      ":meta,:created_at)", msg)
            c.execute("UPDATE conversations SET updated_at=? WHERE id=?", (now_iso(), conv_id))
        return _row(msg) | {"sources": sources or [], "meta": meta or {}}

    def list_messages(self, conv_id: str) -> list[dict]:
        with self.db.connect() as c:
            rows = c.execute("SELECT * FROM messages WHERE conversation_id=? ORDER BY created_at, "
                             "rowid", (conv_id,)).fetchall()
        return [_row(r) for r in rows]

    # ---- metrics & feedback ------------------------------------------------
    def log_request(self, rec: dict) -> None:
        rec = {"id": new_id("r_"), "created_at": now_iso(), **rec}
        cols = ",".join(rec.keys())
        with self.db.connect() as c:
            c.execute(f"INSERT INTO ai_requests ({cols}) VALUES ({','.join('?' * len(rec))})",
                      list(rec.values()))

    def add_feedback(self, message_id: str, rating: int, comment: str | None) -> None:
        with self.db.connect() as c:
            c.execute("INSERT INTO feedback VALUES (?,?,?,?,?)",
                      (new_id("f_"), message_id, rating, comment, now_iso()))

    def metrics_summary(self) -> dict:
        with self.db.connect() as c:
            r = c.execute(
                "SELECT COUNT(*) n, AVG(total_ms) avg_ms, SUM(prompt_tokens+completion_tokens) "
                "tokens, SUM(cost_usd) cost, SUM(insufficient_evidence) insufficient "
                "FROM ai_requests").fetchone()
            fb = c.execute("SELECT SUM(rating>0) up, SUM(rating<0) down FROM feedback").fetchone()
        return {**dict(r), "feedback_up": fb["up"] or 0, "feedback_down": fb["down"] or 0}

    # ---- observability ----------------------------------------------------
    def requests_since(self, since_iso: str) -> list[dict]:
        """Request metrics only: no questions, answers or document text are stored here."""
        with self.db.connect() as c:
            rows = c.execute("SELECT * FROM ai_requests WHERE created_at >= ? ORDER BY created_at",
                             (since_iso,)).fetchall()
        return [dict(r) for r in rows]

    def cost_today(self) -> float:
        """Logged model spend since midnight UTC (the daily budget's meter)."""
        midnight = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        with self.db.connect() as c:
            r = c.execute("SELECT SUM(cost_usd) FROM ai_requests WHERE created_at >= ?",
                          (midnight.isoformat(timespec="seconds"),)).fetchone()
        return r[0] or 0.0

    def feedback_since(self, since_iso: str) -> dict:
        with self.db.connect() as c:
            r = c.execute("SELECT SUM(rating>0) up, SUM(rating<0) down FROM feedback "
                          "WHERE created_at >= ?", (since_iso,)).fetchone()
        return {"up": r["up"] or 0, "down": r["down"] or 0}

    # ---- evaluations ------------------------------------------------------
    def save_eval_run(self, run: dict) -> dict:
        run = {"id": new_id("e_"), "created_at": now_iso(), **run}
        row = {k: json.dumps(v) if k in EVAL_JSON else v
               for k, v in run.items()}
        with self.db.connect() as c:
            c.execute(f"INSERT INTO eval_runs ({','.join(row)}) VALUES "
                      f"({','.join('?' * len(row))})", list(row.values()))
        return run

    def list_eval_runs(self, limit: int = 20) -> list[dict]:
        with self.db.connect() as c:
            rows = c.execute("SELECT id,label,config,llm_provider,llm_model,embedding_provider,"
                             "total,passed,summary,created_at FROM eval_runs "
                             "ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        return [_eval_row(r) for r in rows]

    def get_eval_run(self, run_id: str) -> dict | None:
        with self.db.connect() as c:
            r = c.execute("SELECT * FROM eval_runs WHERE id=?", (run_id,)).fetchone()
        return _eval_row(r) if r else None

    # ---- governance audit trail ------------------------------------------------
    def log_audit(self, rec: dict) -> str:
        rec = {"id": new_id("a_"), "created_at": now_iso(), **rec}
        for k in ("config", "documents", "guardrails"):
            rec[k] = json.dumps(rec.get(k))
        cols = ",".join(rec.keys())
        with self.db.connect() as c:
            c.execute(f"INSERT INTO ai_audit ({cols}) VALUES ({','.join('?' * len(rec))})",
                      list(rec.values()))
        return rec["id"]

    def list_audit(self, limit: int = 50, persona: str | None = None) -> list[dict]:
        sql, params = "SELECT * FROM ai_audit", []
        if persona:
            sql, params = sql + " WHERE persona=?", [persona]
        with self.db.connect() as c:
            rows = c.execute(sql + " ORDER BY created_at DESC, rowid DESC LIMIT ?",
                             [*params, limit]).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            for k in ("config", "documents", "guardrails"):
                d[k] = json.loads(d[k]) if d[k] else None
            out.append(d)
        return out

    def reset_all(self) -> None:
        with self.db.connect() as c:
            for t in ("messages", "conversations", "ai_requests", "feedback", "document_views",
                      "documents", "chunks_fts", "eval_runs", "ai_audit"):
                c.execute(f"DELETE FROM {t}")
