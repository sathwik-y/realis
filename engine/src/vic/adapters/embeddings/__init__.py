from ...config import Settings, get_settings
from .base import EmbeddingClient
from .fake import FakeEmbeddingClient


def get_embeddings(settings: Settings | None = None) -> EmbeddingClient:
    s = settings or get_settings()
    if s.embedding_provider == "gemini":
        from .gemini import GeminiEmbeddingClient

        return GeminiEmbeddingClient(
            api_key=s.gemini_api_key, model=s.embedding_model, dim=s.embedding_dim
        )
    return FakeEmbeddingClient(dim=s.embedding_dim)


__all__ = ["EmbeddingClient", "FakeEmbeddingClient", "get_embeddings"]
