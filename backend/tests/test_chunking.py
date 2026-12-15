import pytest

from app.rag.chunking.text_chunker import chunk_text


def test_empty_text_gives_no_chunks():
    assert chunk_text("") == []
    assert chunk_text("   \n  ") == []


def test_short_text_is_one_chunk():
    assert chunk_text("Hello world.") == ["Hello world."]


def test_long_text_is_split_with_overlap():
    text = " ".join(f"Sentence number {i}." for i in range(200))
    chunks = chunk_text(text, chunk_size=300, overlap=60)
    assert len(chunks) > 3
    assert all(len(c) <= 300 for c in chunks)
    assert chunks[1][:20] in chunks[0] or chunks[0][-30:] in chunks[1]


def test_all_text_is_covered():
    text = "abcdefghij " * 300
    chunks = chunk_text(text, chunk_size=200, overlap=40)
    assert chunks[0].startswith("abcdefghij")
    assert chunks[-1].endswith("abcdefghij")


def test_bad_settings_rejected():
    with pytest.raises(ValueError):
        chunk_text("x", chunk_size=100, overlap=100)
    with pytest.raises(ValueError):
        chunk_text("x", chunk_size=0)