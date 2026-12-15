from app.core.config import get_settings
from app.services.ollama_service import get_client


async def embed_texts(texts: list[str], batch_size: int = 32) -> list[list[float]]:
    """Turn texts into vectors with the local embedding model (one vector per text)."""
    if not texts:
        return []
    settings = get_settings()
    client = get_client()
    vectors: list[list[float]] = []
    for i in range(0, len(texts), batch_size):
        response = await client.embed(
            model=settings.embedding_model,
            input=texts[i : i + batch_size],
        )
        vectors.extend([list(v) for v in response.embeddings])
    return vectors