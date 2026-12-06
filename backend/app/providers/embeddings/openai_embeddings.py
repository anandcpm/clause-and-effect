from openai import OpenAI

from .base import EmbeddingProvider


class OpenAIEmbeddings(EmbeddingProvider):
    name = "openai"
    default_threshold = 0.30

    def __init__(self, api_key: str, model: str, base_url: str | None = None):
        self.client = OpenAI(api_key=api_key, base_url=base_url or None)
        self.model = model
        self.last_token_count = 0

    def embed(self, texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        self.last_token_count = 0
        for i in range(0, len(texts), 96):
            resp = self.client.embeddings.create(model=self.model, input=texts[i : i + 96])
            out.extend(d.embedding for d in resp.data)
            if resp.usage:
                self.last_token_count += resp.usage.total_tokens
        return out
