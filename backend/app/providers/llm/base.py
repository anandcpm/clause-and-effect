"""LLM provider interface.

Any model backend (OpenAI, Anthropic, Gemini, a local Ollama/vLLM server...) plugs in by
implementing this small interface. The RAG service never imports a vendor SDK directly.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Iterator


@dataclass
class ChatMessage:
    role: str  # "system" | "user" | "assistant"
    content: str


@dataclass
class Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    estimated: bool = False  # True when counted approximately (no provider usage data)

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


@dataclass
class StreamResult:
    """Filled in by the provider once a stream finishes."""

    text: str = ""
    usage: Usage = field(default_factory=Usage)


class LLMProvider(ABC):
    name: str = "base"
    model: str = ""

    @abstractmethod
    def stream_chat(
        self, messages: list[ChatMessage], *, temperature: float | None, result: StreamResult
    ) -> Iterator[str]:
        """Yield text deltas. Populate `result` with full text and usage when done."""

    def complete(self, messages: list[ChatMessage], *, temperature: float | None = None,
                 model: str | None = None) -> tuple[str, Usage]:
        result = StreamResult()
        for _ in self.stream_chat(messages, temperature=temperature, result=result):
            pass
        return result.text, result.usage


def estimate_tokens(text: str) -> int:
    """~4 characters per token for English. Good enough for offline estimates."""
    return max(1, len(text) // 4)
