from __future__ import annotations

from abc import ABC, abstractmethod


class EmbeddingProvider(ABC):
    name: str = "base"
    model: str = ""
    #: Sensible default cosine-similarity cut-off for "this chunk is relevant".
    default_threshold: float = 0.3

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]:
        ...

    @property
    def collection_suffix(self) -> str:
        """Vectors from different models are not comparable, so each gets its own collection."""
        return f"{self.name}_{self.model}".replace("-", "_").replace(".", "_").replace("/", "_")
