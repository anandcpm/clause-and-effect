from __future__ import annotations

from typing import Iterator

from openai import OpenAI

from .base import ChatMessage, LLMProvider, StreamResult, Usage, estimate_tokens


class OpenAIProvider(LLMProvider):
    name = "openai"

    def __init__(self, api_key: str, model: str, base_url: str | None = None):
        self.client = OpenAI(api_key=api_key, base_url=base_url or None)
        self.model = model

    def _kwargs(self, temperature: float | None, model: str | None = None) -> dict:
        kw: dict = {"model": model or self.model}
        # Reasoning-style models reject a custom temperature; only send it when given.
        if temperature is not None:
            kw["temperature"] = temperature
        return kw

    def stream_chat(self, messages: list[ChatMessage], *, temperature: float | None,
                    result: StreamResult) -> Iterator[str]:
        stream = self.client.chat.completions.create(
            messages=[{"role": m.role, "content": m.content} for m in messages],
            stream=True,
            stream_options={"include_usage": True},
            **self._kwargs(temperature),
        )
        parts: list[str] = []
        for chunk in stream:
            if chunk.usage:
                result.usage = Usage(chunk.usage.prompt_tokens, chunk.usage.completion_tokens)
            if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                delta = chunk.choices[0].delta.content
                parts.append(delta)
                yield delta
        result.text = "".join(parts)
        if not result.usage.total_tokens:
            result.usage = Usage(
                sum(estimate_tokens(m.content) for m in messages),
                estimate_tokens(result.text), estimated=True,
            )

    def complete(self, messages: list[ChatMessage], *, temperature: float | None = None,
                 model: str | None = None) -> tuple[str, Usage]:
        resp = self.client.chat.completions.create(
            messages=[{"role": m.role, "content": m.content} for m in messages],
            **self._kwargs(temperature, model),
        )
        text = resp.choices[0].message.content or ""
        u = resp.usage
        return text, Usage(u.prompt_tokens, u.completion_tokens) if u else Usage(estimated=True)
