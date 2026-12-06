"""Token prices used to estimate cost (USD per 1M tokens).

These are published list prices at the time of writing; check your provider's pricing page and
edit them here. The model configured in `.env` (LLM_MODEL) always uses the LLM_PRICE_* settings,
so you can correct its price without touching code. Offline (mock/local) requests cost nothing.
"""
from __future__ import annotations

from app.core.config import Settings

LLM_PRICES: dict[str, tuple[float, float]] = {  # model -> (input, output)
    "gpt-4.1": (2.00, 8.00),
    "gpt-4.1-mini": (0.40, 1.60),
    "gpt-4.1-nano": (0.10, 0.40),
    "gpt-4o": (2.50, 10.00),
    "gpt-4o-mini": (0.15, 0.60),
}


def llm_price(settings: Settings, model: str) -> tuple[float, float]:
    if model == settings.llm_model or model not in LLM_PRICES:
        return settings.llm_price_input_per_1m, settings.llm_price_output_per_1m
    return LLM_PRICES[model]


def cost_usd(settings: Settings, provider: str, model: str, prompt_tokens: int,
             completion_tokens: int, embedding_tokens: int = 0,
             embedding_provider: str = "openai") -> float:
    p_in, p_out = llm_price(settings, model)
    llm = 0.0 if provider == "mock" else prompt_tokens / 1e6 * p_in + completion_tokens / 1e6 * p_out
    emb = 0.0 if embedding_provider == "local" else embedding_tokens / 1e6 * settings.embedding_price_per_1m
    return round(llm + emb, 6)
