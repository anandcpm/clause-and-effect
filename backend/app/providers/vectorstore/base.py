"""Vector store interface. ChromaDB today; pgvector / Pinecone / OpenSearch later."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class VectorRecord:
    id: str
    text: str
    embedding: list[float]
    metadata: dict


@dataclass
class VectorHit:
    id: str
    text: str
    metadata: dict
    similarity: float  # cosine similarity, 1.0 = identical direction


class VectorStore(ABC):
    @abstractmethod
    def upsert(self, records: list[VectorRecord]) -> None: ...

    @abstractmethod
    def query(self, embedding: list[float], k: int, where: dict | None = None) -> list[VectorHit]:
        ...

    @abstractmethod
    def delete_document(self, document_id: str) -> None: ...

    @abstractmethod
    def count(self) -> int: ...

    @abstractmethod
    def reset(self) -> None: ...
