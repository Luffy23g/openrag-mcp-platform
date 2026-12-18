"""Shared test setup.

The environment variables below are set BEFORE the app is imported, so the tests
use a throwaway SQLite database and a throwaway data folder in your temp
directory. They never touch your real PostgreSQL, your real Chroma data, or
Ollama.
"""
import hashlib
import os
import tempfile
import types
import uuid

_TMP = tempfile.mkdtemp(prefix="openrag-tests-")
os.environ["OPENRAG_DATABASE_URL"] = f"sqlite+aiosqlite:///{_TMP}/test.db".replace("\\", "/")
os.environ["OPENRAG_SECRET_KEY"] = "t" * 40
os.environ["OPENRAG_DATA_DIR"] = os.path.join(_TMP, "data")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app.api.v1.documents as documents_module  # noqa: E402
import app.rag.generation.answerer as answerer_module  # noqa: E402
from app.main import app  # noqa: E402

PASSWORD = "correct-horse-1"


async def fake_embed(texts, batch_size=32):
    """Tiny deterministic 'embedding': a word-hash histogram. No Ollama needed."""
    vectors = []
    for text in texts:
        v = [0.0] * 16
        for word in text.lower().replace("?", "").replace(".", "").split():
            v[int(hashlib.md5(word.encode()).hexdigest(), 16) % 16] += 1
        vectors.append(v)
    return vectors


class FakeOllama:
    async def chat(self, model, messages, options=None):
        reply = types.SimpleNamespace(content="Open the Admin portal and click Unlock. [1]")
        return types.SimpleNamespace(message=reply)


@pytest.fixture(scope="session")
def client():
    documents_module.embed_texts = fake_embed
    answerer_module.get_client = lambda: FakeOllama()
    with TestClient(app) as c:
        yield c


@pytest.fixture
def make_user(client):
    """Create a fresh user and return (username, auth headers)."""

    def _make():
        username = "u" + uuid.uuid4().hex[:10]
        r = client.post("/api/v1/auth/register", json={"username": username, "password": PASSWORD})
        assert r.status_code == 201, r.text
        r = client.post("/api/v1/auth/login", data={"username": username, "password": PASSWORD})
        assert r.status_code == 200, r.text
        return username, {"Authorization": f"Bearer {r.json()['access_token']}"}

    return _make