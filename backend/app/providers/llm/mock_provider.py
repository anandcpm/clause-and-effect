"""Offline "LLM" used when no API key is configured.

It does NOT generate language. It builds an extractive answer by picking the sentences from
the supplied context that overlap most with the question, and cites them with [n] markers.
This keeps the whole pipeline (retrieval, citations, streaming, permissions) demonstrable
and testable without network access or cost.
"""
from __future__ import annotations

import re
import time
from typing import Iterator

from app.rag.safety import looks_like_injection

from .base import ChatMessage, LLMProvider, StreamResult, Usage, estimate_tokens

_SOURCE_RE = re.compile(r'<source id="(\d+)" title="([^"]*)"[^>]*>(.*?)</source>', re.S)
_WORD_RE = re.compile(r"[a-z0-9]+")
_STOP = set(
    "a an the and or of to in on for with is are was were be by at as it its this that what "
    "which who how why when do does did our we you your i me my from about can should".split()
)


LLM_ONLY_NOTE = (
    "**Offline mode: there is no language model to ask.** This mock only quotes retrieved "
    "documents, and LLM-only mode retrieves none, so it has nothing to say.\n\n"
    "With a real model (set `OPENAI_API_KEY`), an LLM-only answer comes purely from training "
    "data. General questions go fine, but the model has never seen BetterCallAI's internal "
    "documents, so it either declines or invents plausible-sounding details (a hallucination). "
    "Switch the mode to RAG to ground the answer in retrieved, permission-checked passages."
)


def _table_row(line: str) -> str:
    """Turn a Markdown table row into a sentence ("Up to 15%: Account Executive"), so facts
    that live in tables can be quoted. Rows without a digit (headers, |---| separators) are left
    for the filter below, which skips them."""
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    if line.count("|") < 2 or not any(ch.isdigit() for ch in line):
        return line
    return ": ".join(c for c in cells if c) + "."


def _terms(text: str) -> set[str]:
    return {w for w in _WORD_RE.findall(text.lower()) if w not in _STOP and len(w) > 2}


class MockProvider(LLMProvider):
    name = "mock"

    def __init__(self, model: str = "offline-extractive", delay: float = 0.012):
        self.model = model
        self.delay = delay

    def _answer(self, messages: list[ChatMessage]) -> str:
        user = messages[-1].content
        q_match = re.search(r"<question>(.*?)</question>", user, re.S)
        question = q_match.group(1).strip() if q_match else user
        if "Suggest follow-up questions" in user:
            return self._followups(user)
        if not q_match:  # Playground "LLM only": no retrieval, so no context at all
            return LLM_ONLY_NOTE
        sources = _SOURCE_RE.findall(user)
        if not sources:
            return ("I don't have enough information in the available documents to answer "
                    "that. Try rephrasing, or ask an administrator whether the relevant "
                    "documents are indexed and shared with your role.")
        q_terms = _terms(question)
        scored: list[tuple[float, int, str]] = []
        for sid, title, body in sources:
            for sent in re.split(r"(?<=[.!?])\s+|\n+", body):
                sent = _table_row(sent)
                sent = re.sub(r"\*\*|__|`", "", sent).strip(" -*#>\t")
                if (len(sent) < 30 or sent.lower().startswith("synthetic data")
                        or sent.count("|") >= 2 or sent.rstrip(".") == title
                        or looks_like_injection(sent)):  # never repeat planted instructions
                    continue
                overlap = len(q_terms & _terms(sent))
                if overlap:
                    scored.append((overlap + (0.2 if sid == "1" else 0), int(sid), sent))
        if not scored:
            return ("I don't have enough information in the available documents to answer "
                    "that. The retrieved passages don't appear to address the question directly.")
        scored.sort(key=lambda s: -s[0])
        picked, seen = [], set()
        for _, sid, sent in scored:
            if sent in seen:
                continue
            seen.add(sent)
            picked.append(f"- {sent.rstrip('.')}. [{sid}]")
            if len(picked) == 4:
                break
        return "Here is what the documents say:\n\n" + "\n".join(picked)

    def _followups(self, user: str) -> str:
        titles = re.findall(r"TITLE: (.+)", user)[:3]
        qs = [f"What else does \"{t.strip()}\" cover?" for t in titles]
        qs += ["Which customers are most relevant to this?", "Who owns this internally?"]
        return "\n".join(qs[:3])

    def complete(self, messages: list[ChatMessage], *, temperature: float | None = None,
                 model: str | None = None) -> tuple[str, Usage]:
        text = self._answer(messages)  # no simulated typing delay for non-streaming calls
        return text, Usage(sum(estimate_tokens(m.content) for m in messages),
                           estimate_tokens(text), True)

    def stream_chat(self, messages: list[ChatMessage], *, temperature: float | None,
                    result: StreamResult) -> Iterator[str]:
        text = self._answer(messages)
        for token in re.findall(r"\S+\s*", text):
            if self.delay:
                time.sleep(self.delay)
            yield token
        result.text = text
        result.usage = Usage(
            sum(estimate_tokens(m.content) for m in messages), estimate_tokens(text), True
        )
