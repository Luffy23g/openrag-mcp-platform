import chromadb

from app.core.config import get_settings

COLLECTION_NAME = "documents"
_client = None


def get_collection():
    """Open (or create) the persistent ChromaDB collection stored under data/chroma."""
    global _client
    if _client is None:
        path = get_settings().data_dir / "chroma"
        path.mkdir(parents=True, exist_ok=True)
        _client = chromadb.PersistentClient(path=str(path))
    return _client.get_or_create_collection(
        name=COLLECTION_NAME,
        configuration={"hnsw": {"space": "cosine"}},
    )


def add_chunks(doc_id, filename, chunks, embeddings, collection=None) -> int:
    """Store chunks and their vectors. Re-adding the same doc_id overwrites its chunks."""
    if len(chunks) != len(embeddings):
        raise ValueError("chunks and embeddings must have the same length")
    if not chunks:
        return 0
    collection = collection or get_collection()
    collection.upsert(
        ids=[f"{doc_id}:{i}" for i in range(len(chunks))],
        documents=chunks,
        embeddings=embeddings,
        metadatas=[
            {"doc_id": doc_id, "filename": filename, "chunk_index": i}
            for i in range(len(chunks))
        ],
    )
    return len(chunks)


def search(query_embedding, k=4, doc_ids=None, collection=None) -> list[dict]:
    """Return the k most similar chunks (smaller distance = more similar)."""
    collection = collection or get_collection()
    where = {"doc_id": {"$in": list(doc_ids)}} if doc_ids else None
    result = collection.query(
        query_embeddings=[query_embedding],
        n_results=k,
        where=where,
        include=["documents", "metadatas", "distances"],
    )
    hits = []
    for text, meta, dist in zip(
        result["documents"][0], result["metadatas"][0], result["distances"][0]
    ):
        hits.append(
            {
                "text": text,
                "doc_id": meta["doc_id"],
                "filename": meta["filename"],
                "chunk_index": meta["chunk_index"],
                "distance": dist,
            }
        )
    return hits


def delete_document(doc_id, collection=None) -> None:
    collection = collection or get_collection()
    collection.delete(where={"doc_id": doc_id})