"""Permission-scoped answer cache: the cheapest LLM call is the one you don't make.

Enterprise assistants see the same questions again and again ("how many PTO days?"). Serving a
recent answer from cache costs nothing and returns instantly. The catch is permissions: an answer
built from confidential sources must never be served to someone who can't read them. So the key
includes the asker's *access scope* (departments + clearance), not just the question, plus a
corpus version so a re-indexed or deleted document invalidates old answers.

In-memory and per process on purpose: cached answers contain document-derived text, and this demo
never writes that to disk outside the documents themselves. Production systems use a shared
cache (Redis) and often match semantically similar questions, not just identical ones.
"""
from __future__ import annotations

import re
import time
from collections import OrderedDict

from app.permissions.personas import Persona

TTL_SECONDS = 3600
MAX_ITEMS = 500


def normalize(question: str) -> str:
    return re.sub(r"\s+", " ", question.lower()).strip(" ?.!")


def access_scope(persona: Persona) -> str:
    if persona.client:
        return f"client:{persona.client}"
    return "all" if persona.can_view_confidential else ",".join(sorted(persona.departments))


def corpus_version(docs: dict[str, dict]) -> str:
    stamps = [d.get("indexed_at") or "" for d in docs.values()]
    return f"{len(docs)}:{max(stamps, default='')}"


class AnswerCache:
    def __init__(self, ttl: int = TTL_SECONDS, max_items: int = MAX_ITEMS):
        self.ttl, self.max_items = ttl, max_items
        self._d: OrderedDict[tuple, tuple[float, dict]] = OrderedDict()

    def get(self, key: tuple) -> dict | None:
        hit = self._d.get(key)
        if not hit or time.time() - hit[0] > self.ttl:
            self._d.pop(key, None)
            return None
        self._d.move_to_end(key)
        return hit[1]

    def put(self, key: tuple, value: dict) -> None:
        self._d[key] = (time.time(), value)
        self._d.move_to_end(key)
        while len(self._d) > self.max_items:
            self._d.popitem(last=False)

    def clear(self) -> None:
        self._d.clear()
