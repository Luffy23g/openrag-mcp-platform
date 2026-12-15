from fastapi import APIRouter, HTTPException
from ollama import ResponseError
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.services import ollama_service

router = APIRouter(tags=["chat"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    model: str | None = None


@router.post("/chat")
async def chat(request: ChatRequest):
    model = request.model or get_settings().default_model
    try:
        reply = await ollama_service.chat(request.message, model)
    except ConnectionError:
        raise HTTPException(status_code=503, detail="Ollama is not running or not reachable.")
    except ResponseError as e:
        status = 404 if e.status_code == 404 else 502
        raise HTTPException(status_code=status, detail=e.error)
    return {"response": reply, "model": model}