import chromadb
import pytest

from app.rag.retrieval import vector_store


@pytest.fixture
def collection(tmp_path):
    client = chromadb.PersistentClient(path=str(tmp_path))
    return client.get_or_create_collection(
        "test_docs", configuration={"hnsw": {"space": "cosine"}}
    )


def test_search_returns_nearest_chunk(collection):
    vector_store.add_chunks(
        "d1", "a.txt", ["about cats", "about cars"], [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]],
        collection=collection,
    )
    hits = vector_store.search([0.9, 0.1, 0.0], k=1, collection=collection)
    assert hits[0]["text"] == "about cats"
    assert hits[0]["filename"] == "a.txt"
    assert hits[0]["chunk_index"] == 0


def test_filter_by_document(collection):
    vector_store.add_chunks("d1", "a.txt", ["cats"], [[1.0, 0.0, 0.0]], collection=collection)
    vector_store.add_chunks("d2", "b.txt", ["dogs"], [[1.0, 0.1, 0.0]], collection=collection)
    hits = vector_store.search([1.0, 0.0, 0.0], k=5, doc_ids=["d2"], collection=collection)
    assert [h["doc_id"] for h in hits] == ["d2"]


def test_delete_document(collection):
    vector_store.add_chunks("d1", "a.txt", ["cats"], [[1.0, 0.0, 0.0]], collection=collection)
    vector_store.delete_document("d1", collection=collection)
    assert collection.count() == 0


def test_re_adding_overwrites(collection):
    vector_store.add_chunks("d1", "a.txt", ["v1"], [[1.0, 0.0, 0.0]], collection=collection)
    vector_store.add_chunks("d1", "a.txt", ["v2"], [[1.0, 0.0, 0.0]], collection=collection)
    assert collection.count() == 1


def test_length_mismatch_rejected(collection):
    with pytest.raises(ValueError):
        vector_store.add_chunks("d1", "a.txt", ["a", "b"], [[1.0, 0.0]], collection=collection)