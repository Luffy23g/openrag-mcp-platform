from ollama import AsyncClient

from app.core.config import get_settings


def get_client() -> AsyncClient:
    settings = get_settings()
    return AsyncClient(host=settings.ollama_base_url, timeout=settings.ollama_timeout)


async def list_models() -> list[dict]:
    response = await get_client().list()
    return [
        {"name": m.model, "size_bytes": int(m.size) if m.size else None}
        for m in response.models
    ]


async def chat(message: str, model: str) -> str:
    result = await get_client().chat(
        model=model,
        messages=[{"role": "user", "content": message}],
    )
    return result.message.content