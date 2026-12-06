from app.core.config import Settings

from .base import LLMProvider


def build_llm(settings: Settings) -> LLMProvider:
    provider = settings.resolved_llm_provider
    if provider == "openai":
        from .openai_provider import OpenAIProvider

        if not settings.openai_api_key:
            raise RuntimeError("LLM_PROVIDER=openai but OPENAI_API_KEY is empty")
        return OpenAIProvider(settings.openai_api_key, settings.llm_model,
                              settings.openai_base_url or None)
    if provider == "mock":
        from .mock_provider import MockProvider

        return MockProvider()
    # Extension point: "anthropic", "gemini", "ollama" providers implement LLMProvider.
    raise ValueError(f"Unknown LLM_PROVIDER '{provider}'")
