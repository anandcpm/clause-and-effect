"""Offline embeddings via the "hashing trick".

Each word and word-pair is hashed into one of N buckets; the vector is the (sub-linear) term
frequency per bucket, L2-normalised. Similar wording -> similar vectors. Unlike a neural
embedding model it does not understand synonyms ("PTO" vs "vacation"), which makes it a nice
teaching contrast in the AI Playground later.
"""
from __future__ import annotations

import hashlib
import math
import re

from .base import EmbeddingProvider

_WORD = re.compile(r"[a-z0-9]+")
_STOP = set(
    "a an the and or of to in on for with is are was were be by at as it its this that what "
    "which who how why when do does did our we you your i me my from about can should will "
    "has have had not but if so than then there their they them these those".split()
)


def _stem(w: str) -> str:
    for suf in ("ing", "ies", "es", "ed", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)]
    return w


class LocalHashEmbeddings(EmbeddingProvider):
    name = "local"
    default_threshold = 0.11

    def __init__(self, dims: int = 8192):
        self.dims = dims
        self.model = f"hash{dims}"

    def _bucket(self, token: str) -> int:
        return int.from_bytes(hashlib.md5(token.encode()).digest()[:4], "little") % self.dims

    def _vec(self, text: str) -> list[float]:
        words = [_stem(w) for w in _WORD.findall(text.lower()) if w not in _STOP]
        v = [0.0] * self.dims
        for w in words:
            v[self._bucket(w)] += 1.0
        for a, b in zip(words, words[1:]):
            v[self._bucket(a + "_" + b)] += 0.5
        v = [math.log1p(x) for x in v]
        norm = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / norm for x in v]

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]
