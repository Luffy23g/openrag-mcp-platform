from fastapi import APIRouter, HTTPException

from app.core.config import get_settings
from app.services import ollama_service

router = APIRouter(tags=["models"])


def _installed(name: str, names: set[str]) -> bool:
    # Ollama stores "nomic-embed-text" as "nomic-embed-text:latest"
    return name in names or f"{name}:latest" in names


@router.get("/models")
async def list_models():
    settings = get_settings()
    try:
        installed = await ollama_service.list_models()
    except ConnectionError:
        raise HTTPException(status_code=503, detail="Ollama is not running or not reachable.")

    names = {m["name"] for m in installed}
    return {
        "default_model": settings.default_model,
        "default_model_available": _installed(settings.default_model, names),
        "embedding_model": settings.embedding_model,
        "embedding_model_available": _installed(settings.embedding_model, names),
        "models": installed,
    }