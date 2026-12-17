import uuid

from fastapi import APIRouter, File, HTTPException, UploadFile
from ollama import ResponseError
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.db.models import Document, User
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


async def _allowed_doc_ids(
    session: DbSession, user: User, requested: list[str] | None
) -> list[str]:
    """The document ids this user may search: their own, narrowed by the request."""
    rows = await session.scalars(select(Document.id).where(Document.owner_id == user.id))
    owned = set(rows)
    if requested is None:
        return sorted(owned)
    return [d for d in requested if d in owned]


@router.get("")
async def list_documents(session: DbSession, user: CurrentUser):
    rows = await session.scalars(
        select(Document).where(Document.owner_id == user.id).order_by(Document.created_at)
    )
    return [
        {
            "doc_id": d.id,
            "filename": d.filename,
            "chunks": d.chunk_count,
            "created_at": d.created_at,
        }
        for d in rows
    ]


@router.post("", status_code=201)
async def upload_document(
    session: DbSession, user: CurrentUser, file: UploadFile = File(...)
):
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
    filename = (file.filename or "unnamed")[:255]
    vector_store.add_chunks(doc_id, filename, chunks, vectors)
    session.add(
        Document(id=doc_id, owner_id=user.id, filename=filename, chunk_count=len(chunks))
    )
    try:
        await session.commit()
    except Exception:
        await session.rollback()
        vector_store.delete_document(doc_id)  # do not leave orphan vectors behind
        raise
    return {"doc_id": doc_id, "filename": filename, "chunks": len(chunks)}


@router.post("/ask")
async def ask(body: AskRequest, session: DbSession, user: CurrentUser):
    allowed = await _allowed_doc_ids(session, user, body.doc_ids)
    if not allowed:
        return {"question": body.question, "results": []}
    try:
        vectors = await embed_texts([body.question])
    except (ConnectionError, ResponseError) as exc:
        raise _ollama_error(exc)
    hits = vector_store.search(vectors[0], k=body.k, doc_ids=allowed)
    return {"question": body.question, "results": hits}


@router.post("/answer")
async def answer(body: AnswerRequest, session: DbSession, user: CurrentUser):
    """Retrieve the best chunks, then let the LLM answer from them only."""
    settings = get_settings()
    allowed = await _allowed_doc_ids(session, user, body.doc_ids)
    if not allowed:
        return {"answer": NOT_FOUND, "grounded": False, "model": None, "sources": []}
    try:
        vectors = await embed_texts([body.question])
        hits = vector_store.search(vectors[0], k=body.k, doc_ids=allowed)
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
async def delete_document(doc_id: str, session: DbSession, user: CurrentUser):
    doc = await session.get(Document, doc_id)
    if doc is None or doc.owner_id != user.id:
        # Same answer for "missing" and "someone else's", so ids cannot be probed.
        raise HTTPException(status_code=404, detail="Document not found")
    vector_store.delete_document(doc_id)
    await session.delete(doc)
    await session.commit()
    return {"deleted": doc_id}