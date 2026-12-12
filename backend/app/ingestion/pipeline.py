"""Ingestion pipeline: extract -> chunk -> embed -> store (steps 1-5)."""
from __future__ import annotations

import logging
import re
from pathlib import Path

from app.db.repository import Repository, new_id, now_iso
from app.permissions.personas import CLIENTS, DEPARTMENTS, SENSITIVITIES
from app.providers.embeddings.base import EmbeddingProvider
from app.providers.vectorstore.base import VectorRecord, VectorStore

from .chunker import chunk_text
from .extractors import extract_text

log = logging.getLogger(__name__)

# current = the authoritative version; superseded = kept for history but replaced; draft = unapproved
LIFECYCLES = ("current", "superseded", "draft")


def _title_from(text: str, filename: str) -> str:
    m = re.search(r"^#\s+(.+)$", text, re.M)
    return m.group(1).strip() if m else Path(filename).stem.replace("-", " ").replace("_", " ").title()


def _summary(text: str) -> str:
    for para in re.split(r"\n\s*\n", text):
        p = para.strip()
        if p and not p.startswith(("#", ">", "|", "-")) and len(p) > 60:
            return (p[:220] + "…") if len(p) > 220 else p
    return ""


class IngestionPipeline:
    def __init__(self, repo: Repository, embeddings: EmbeddingProvider, store: VectorStore,
                 chunk_size: int, chunk_overlap: int):
        self.repo = repo
        self.embeddings = embeddings
        self.store = store
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def register(self, filename: str, data: bytes, *, overrides: dict | None = None,
                 doc_id: str | None = None, is_seed: bool = False) -> dict:
        """Extract text and create the document row (status=pending). Fast; no API calls."""
        text, meta = extract_text(filename, data)
        meta = {**meta, **{k: v for k, v in (overrides or {}).items() if v}}
        department = meta.get("department", "Legal")
        sensitivity = meta.get("sensitivity", "department")
        if department not in DEPARTMENTS:
            raise ValueError(f"Unknown department '{department}'")
        if sensitivity not in SENSITIVITIES:
            raise ValueError(f"Unknown sensitivity '{sensitivity}'")
        client = str(meta.get("client") or "")
        if (sensitivity == "privileged") != bool(client):
            raise ValueError("Privileged documents need a client, and only they may have one")
        if client and client not in CLIENTS:
            raise ValueError(f"Unknown client '{client}'")
        if client and not is_seed:
            # Matter files come from the client's matter workspace (the seed set here), never
            # from uploads: an upload must not be able to plant text in a client's matter.
            raise ValueError("Client matter files cannot be uploaded")
        doc = {
            "id": doc_id or meta.get("id") or new_id("d_"),
            "title": meta.get("title") or _title_from(text, filename),
            "filename": filename,
            "file_type": filename.rsplit(".", 1)[-1].lower(),
            "department": department,
            "doc_type": meta.get("doc_type", "Document"),
            "source": meta.get("source", "Local Upload"),
            "sensitivity": sensitivity,
            "client": client,
            "author": meta.get("author"),
            "doc_date": str(meta.get("date")) if meta.get("date") else None,
            "customers": meta.get("customers") or [],
            "products": meta.get("products") or [],
            "summary": meta.get("summary") or _summary(text),
            "content": text,
            "char_count": len(text),
            "is_seed": int(is_seed),
            "lifecycle": meta.get("lifecycle") if meta.get("lifecycle") in LIFECYCLES else "current",
            "superseded_by": meta.get("superseded_by"),
            "status": "pending",
        }
        return self.repo.insert_document(doc)

    def index(self, doc_id: str) -> dict:
        """Chunk, embed and store one registered document. Updates status as it goes."""
        doc = self.repo.get_document(doc_id)
        if not doc:
            raise KeyError(doc_id)
        self.repo.update_document(doc_id, status="processing", error=None)
        try:
            chunks = chunk_text(doc["content"] or "", self.chunk_size, self.chunk_overlap)
            if not chunks:
                raise ValueError("No extractable text found in document")
            # Prefixing title + section gives each chunk context for better retrieval.
            embed_inputs = [f"{doc['title']}\n{c.heading}\n{c.text}" for c in chunks]
            vectors = self.embeddings.embed(embed_inputs)
            self.store.delete_document(doc_id)
            self.store.upsert([
                VectorRecord(
                    id=f"{doc_id}::{c.index}", text=c.text, embedding=v,
                    metadata={
                        "document_id": doc_id, "chunk_index": c.index, "title": doc["title"],
                        "heading": c.heading, "department": doc["department"],
                        "doc_type": doc["doc_type"], "source": doc["source"],
                        "sensitivity": doc["sensitivity"], "filename": doc["filename"],
                        "client": doc.get("client") or "",
                    },
                )
                for c, v in zip(chunks, vectors)
            ])
            self.repo.replace_chunks(doc_id, doc["title"],
                                     [(c.index, c.heading, c.text) for c in chunks])
            self.repo.update_document(doc_id, status="indexed", chunk_count=len(chunks),
                                      indexed_at=now_iso())
            log.info("Indexed document %s (%d chunks)", doc_id, len(chunks))
        except Exception as e:  # noqa: BLE001 - surface any failure as document status
            log.exception("Indexing failed for %s", doc_id)
            self.repo.update_document(doc_id, status="failed", error=str(e)[:500])
        return self.repo.get_document(doc_id)

    def ingest(self, filename: str, data: bytes, **kw) -> dict:
        doc = self.register(filename, data, **kw)
        return self.index(doc["id"])

    def delete(self, doc_id: str) -> None:
        self.store.delete_document(doc_id)
        self.repo.delete_document(doc_id)
