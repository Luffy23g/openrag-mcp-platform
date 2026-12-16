import uuid

from fastapi import APIRouter, File, HTTPException, UploadFile
from ollama import ResponseError
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.rag.chunking.text_chunker import chunk_text
from app.rag.embeddings.ollama_embedder import embed_texts
from app.rag.generation.answerer import NOT_FOUND, generate_answer, select_relevant
from app.rag.ingestion.loaders import extract_text
from app.rag.retrieval import vector_store

router = APIRouter(prefix="/documents", tags=["documents"])

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    doc_ids: list[str] | None = None
    k: int = Field(default=4, ge=1, le=10)


class AnswerRequest(AskRequest):
    model: str | None = None


def _ollama_error(exc: Exception) -> HTTPException:
    if isinstance(exc, ConnectionError):
        return HTTPException(status_code=503, detail="Cannot reach Ollama. Is it running?")
    if getattr(exc, "status_code", None) == 404:
        return HTTPException(status_code=404, detail=f"Model not found: {exc}")
    return HTTPException(status_code=502, detail=f"Ollama error: {exc}")


@router.post("", status_code=201)
async def upload_document(file: UploadFile = File(...)):
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File is larger than 10 MB")
    try:
        text = extract_text(file.filename, data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    settings = get_settings()
    chunks = chunk_text(text, settings.chunk_size, settings.chunk_overlap)
    if not chunks:
        raise HTTPException(
            status_code=400,
            detail="No readable text found (a scanned PDF needs OCR, which is not supported yet)",
        )

    try:
        vectors = await embed_texts(chunks)
    except (ConnectionError, ResponseError) as exc:
        raise _ollama_error(exc)

    doc_id = uuid.uuid4().hex[:12]
    vector_store.add_chunks(doc_id, file.filename or "unnamed", chunks, vectors)
    return {"doc_id": doc_id, "filename": file.filename, "chunks": len(chunks)}


@router.post("/ask")
async def ask(body: AskRequest):
    try:
        vectors = await embed_texts([body.question])
    except (ConnectionError, ResponseError) as exc:
        raise _ollama_error(exc)
    hits = vector_store.search(vectors[0], k=body.k, doc_ids=body.doc_ids)
    return {"question": body.question, "results": hits}


@router.post("/answer")
async def answer(body: AnswerRequest):
    """Retrieve the best chunks, then let the LLM answer from them only."""
    settings = get_settings()
    try:
        vectors = await embed_texts([body.question])
        hits = vector_store.search(vectors[0], k=body.k, doc_ids=body.doc_ids)
        relevant = select_relevant(hits)
        if not relevant:
            # Nothing close enough: do not ask the model, so it cannot make something up.
            return {"answer": NOT_FOUND, "grounded": False, "model": None, "sources": []}
        text = await generate_answer(body.question, relevant, body.model)
    except (ConnectionError, ResponseError) as exc:
        raise _ollama_error(exc)

    sources = [
        {
            "n": i,
            "filename": h["filename"],
            "doc_id": h["doc_id"],
            "chunk_index": h["chunk_index"],
            "distance": round(h["distance"], 3),
        }
        for i, h in enumerate(relevant, start=1)
    ]
    return {
        "answer": text,
        "grounded": True,
        "model": body.model or settings.default_model,
        "sources": sources,
    }


@router.delete("/{doc_id}")
async def delete_document(doc_id: str):
    vector_store.delete_document(doc_id)
    return {"deleted": doc_id}