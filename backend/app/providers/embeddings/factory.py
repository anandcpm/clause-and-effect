from app.core.config import Settings

from .base import EmbeddingProvider


def build_embeddings(settings: Settings) -> EmbeddingProvider:
    provider = settings.resolved_embedding_provider
    if provider == "openai":
        from .openai_embeddings import OpenAIEmbeddings

        if not settings.openai_api_key:
            raise RuntimeError("EMBEDDING_PROVIDER=openai but OPENAI_API_KEY is empty")
        return OpenAIEmbeddings(settings.openai_api_key, settings.embedding_model,
                                settings.openai_base_url or None)
    if provider == "local":
        from .local_embeddings import LocalHashEmbeddings

        return LocalHashEmbeddings()
    raise ValueError(f"Unknown EMBEDDING_PROVIDER '{provider}'")
