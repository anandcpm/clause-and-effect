"""Spend cap for a shared deployment: a provider that answers with the real model until the
day's logged cost reaches the budget, then with the offline mock until midnight UTC.

It wraps the real provider rather than changing the services, so everything downstream
(cost, the "offline mode" chip, the Playground's model picker) follows `name` and `model`.
"""
from __future__ import annotations

import logging
from typing import Callable, Iterator

from .base import ChatMessage, LLMProvider, StreamResult, Usage

log = logging.getLogger(__name__)


class BudgetedLLM(LLMProvider):
    def __init__(self, primary: LLMProvider, fallback: LLMProvider, budget_usd: float,
                 spent_today: Callable[[], float]):
        self.primary, self.fallback = primary, fallback
        self.budget_usd, self.spent_today = budget_usd, spent_today
        self._was_over = False

    @property
    def over_budget(self) -> bool:
        over = self.spent_today() >= self.budget_usd
        if over and not self._was_over:
            log.warning("Daily LLM budget of $%.2f reached: answering in offline mode until "
                        "midnight UTC", self.budget_usd)
        self._was_over = over
        return over

    def _active(self) -> LLMProvider:
        return self.fallback if self.over_budget else self.primary

    @property
    def name(self) -> str:  # type: ignore[override]
        return self._active().name

    @property
    def model(self) -> str:  # type: ignore[override]
        return self._active().model

    def stream_chat(self, messages: list[ChatMessage], *, temperature: float | None,
                    result: StreamResult) -> Iterator[str]:
        return self._active().stream_chat(messages, temperature=temperature, result=result)

    def complete(self, messages: list[ChatMessage], *, temperature: float | None = None,
                 model: str | None = None) -> tuple[str, Usage]:
        active = self._active()
        return active.complete(messages, temperature=temperature,
                               model=model if active is self.primary else None)
