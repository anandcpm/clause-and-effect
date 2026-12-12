"""SQLite application database (documents, conversations, request metrics).

Plain `sqlite3` keeps the learning surface small. All SQL lives in `repository.py`, so moving
to PostgreSQL later means swapping this module, not the routes.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    filename TEXT NOT NULL,
    file_type TEXT NOT NULL,
    department TEXT NOT NULL,
    doc_type TEXT NOT NULL,
    source TEXT NOT NULL,
    sensitivity TEXT NOT NULL DEFAULT 'department',
    client TEXT NOT NULL DEFAULT '',
    author TEXT,
    doc_date TEXT,
    customers TEXT DEFAULT '[]',
    products TEXT DEFAULT '[]',
    summary TEXT,
    content TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    error TEXT,
    chunk_count INTEGER DEFAULT 0,
    char_count INTEGER DEFAULT 0,
    is_seed INTEGER DEFAULT 0,
    lifecycle TEXT DEFAULT 'current',
    superseded_by TEXT,
    created_at TEXT NOT NULL,
    indexed_at TEXT
);
CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    persona TEXT NOT NULL,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    sources TEXT DEFAULT '[]',
    meta TEXT DEFAULT '{}',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ai_requests (
    id TEXT PRIMARY KEY,
    conversation_id TEXT,
    persona TEXT,
    llm_provider TEXT,
    llm_model TEXT,
    embedding_provider TEXT,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    embedding_tokens INTEGER,
    tokens_estimated INTEGER,
    cost_usd REAL,
    retrieval_ms REAL,
    llm_ms REAL,
    total_ms REAL,
    chunks_retrieved INTEGER,
    chunks_blocked INTEGER,
    top_similarity REAL,
    insufficient_evidence INTEGER,
    kind TEXT DEFAULT 'chat',
    retrieval_mode TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS feedback (
    id TEXT PRIMARY KEY,
    message_id TEXT NOT NULL,
    rating INTEGER NOT NULL,
    comment TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS document_views (
    document_id TEXT NOT NULL,
    persona TEXT NOT NULL,
    viewed_at TEXT NOT NULL
);
-- Keyword index (Phase 2): one row per chunk, BM25-ranked full-text search.
-- porter = English stemming ("employees" matches "employee").
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    chunk_id UNINDEXED, document_id UNINDEXED, chunk_index UNINDEXED,
    title, heading, text,
    tokenize = 'porter unicode61'
);
-- Evaluation runs (Phase 3): one row per run; per-question results stored as JSON.
CREATE TABLE IF NOT EXISTS eval_runs (
    id TEXT PRIMARY KEY,
    label TEXT,
    config TEXT NOT NULL,
    llm_provider TEXT,
    llm_model TEXT,
    embedding_provider TEXT,
    total INTEGER NOT NULL,
    passed INTEGER NOT NULL,
    summary TEXT NOT NULL,
    results TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_requests_created ON ai_requests(created_at);
-- Governance audit trail: one row per AI request. Metadata only: which documents were
-- used, what access control withheld and what guardrails did. Never question/answer text.
CREATE TABLE IF NOT EXISTS ai_audit (
    id TEXT PRIMARY KEY,
    persona TEXT NOT NULL,
    kind TEXT NOT NULL,
    config TEXT,
    documents TEXT,
    withheld INTEGER DEFAULT 0,
    guardrails TEXT,
    outcome TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_audit_created ON ai_audit(created_at);
CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages(conversation_id);
CREATE INDEX IF NOT EXISTS idx_views_persona ON document_views(persona, viewed_at);
"""


class Database:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as c:
            c.executescript(SCHEMA)
            self._migrate(c)

    @staticmethod
    def _migrate(c: sqlite3.Connection) -> None:
        """Add columns introduced after a database was first created."""
        added = {
            "ai_requests": (("kind", "TEXT DEFAULT 'chat'"), ("retrieval_mode", "TEXT")),
            "documents": (("lifecycle", "TEXT DEFAULT 'current'"), ("superseded_by", "TEXT"),
                          ("client", "TEXT NOT NULL DEFAULT ''")),
            "conversations": (("owner", "TEXT NOT NULL DEFAULT ''"),),
        }
        for table, columns in added.items():
            cols = {r[1] for r in c.execute(f"PRAGMA table_info({table})")}
            for name, ddl in columns:
                if name not in cols:
                    c.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()
