from __future__ import annotations

from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings

from .base import VectorHit, VectorRecord, VectorStore


class ChromaVectorStore(VectorStore):
    def __init__(self, path: Path, collection: str):
        self.client = chromadb.PersistentClient(
            path=str(path), settings=ChromaSettings(anonymized_telemetry=False, allow_reset=True)
        )
        self.collection_name = collection
        self._col = self._get()

    def _get(self):
        # We always pass our own embeddings, so no Chroma embedding function is attached.
        return self.client.get_or_create_collection(
            self.collection_name, metadata={"hnsw:space": "cosine"}, embedding_function=None
        )

    def upsert(self, records: list[VectorRecord]) -> None:
        if not records:
            return
        self._col.upsert(
            ids=[r.id for r in records],
            documents=[r.text for r in records],
            embeddings=[r.embedding for r in records],
            metadatas=[r.metadata for r in records],
        )

    def query(self, embedding: list[float], k: int, where: dict | None = None) -> list[VectorHit]:
        if self._col.count() == 0:
            return []
        res = self._col.query(
            query_embeddings=[embedding], n_results=k, where=where or None,
            include=["documents", "metadatas", "distances"],
        )
        hits = []
        for i, cid in enumerate(res["ids"][0]):
            hits.append(VectorHit(
                id=cid, text=res["documents"][0][i], metadata=res["metadatas"][0][i],
                similarity=round(1.0 - float(res["distances"][0][i]), 4),
            ))
        return hits

    def delete_document(self, document_id: str) -> None:
        self._col.delete(where={"document_id": document_id})

    def count(self) -> int:
        return self._col.count()

    def reset(self) -> None:
        try:
            self.client.delete_collection(self.collection_name)
        except Exception:  # noqa: BLE001 - collection may not exist yet
            pass
        self._col = self._get()
