import time

import jwt

from app.core.config import get_settings

PASSWORD = "correct-horse-1"

API = "/api/v1"
NOTE = b"Alice private note: the vault code procedure is to ring the supervisor and choose Reset PIN."
QUESTION = {"question": "ring the supervisor and choose Reset PIN"}


# ---------- registration and login ----------
def test_register_and_me(client, make_user):
    username, headers = make_user()
    assert client.get(f"{API}/auth/me", headers=headers).json()["username"] == username


def test_duplicate_username_is_rejected_case_insensitively(client, make_user):
    username, _ = make_user()
    r = client.post(f"{API}/auth/register", json={"username": username.upper(), "password": PASSWORD})
    assert r.status_code == 409


def test_short_password_is_rejected(client):
    r = client.post(f"{API}/auth/register", json={"username": "shorty", "password": "short"})
    assert r.status_code == 422


def test_bad_username_is_rejected(client):
    r = client.post(f"{API}/auth/register", json={"username": "bo b!", "password": PASSWORD})
    assert r.status_code == 422


def test_wrong_password_and_unknown_user_both_401(client, make_user):
    username, _ = make_user()
    assert client.post(f"{API}/auth/login", data={"username": username, "password": "wrong-password-1"}).status_code == 401
    assert client.post(f"{API}/auth/login", data={"username": "ghost-user", "password": PASSWORD}).status_code == 401


def test_registration_can_be_closed(client):
    settings = get_settings()
    settings.allow_registration = False
    try:
        r = client.post(f"{API}/auth/register", json={"username": "latecomer", "password": PASSWORD})
        assert r.status_code == 403
    finally:
        settings.allow_registration = True


# ---------- tokens ----------
def test_no_token_and_bad_token_are_401(client):
    assert client.get(f"{API}/documents").status_code == 401
    assert client.get(f"{API}/auth/me", headers={"Authorization": "Bearer abc"}).status_code == 401


def test_expired_token_is_401(client):
    token = jwt.encode({"sub": "1", "exp": int(time.time()) - 10}, get_settings().secret_key, algorithm="HS256")
    assert client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_token_signed_with_wrong_key_is_401(client):
    token = jwt.encode({"sub": "1", "exp": int(time.time()) + 999}, "y" * 40, algorithm="HS256")
    assert client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


# ---------- documents and answers ----------
def upload(client, headers, name="note.txt", data=NOTE):
    r = client.post(f"{API}/documents", headers=headers, files={"file": (name, data)})
    assert r.status_code == 201, r.text
    return r.json()["doc_id"]


def test_upload_list_ask_answer_delete(client, make_user):
    _, headers = make_user()
    doc_id = upload(client, headers)

    listed = client.get(f"{API}/documents", headers=headers).json()
    assert [d["doc_id"] for d in listed] == [doc_id]

    found = client.post(f"{API}/documents/ask", headers=headers, json=QUESTION).json()
    assert len(found["results"]) == 1

    answer = client.post(f"{API}/documents/answer", headers=headers, json=QUESTION).json()
    assert answer["grounded"] is True
    assert answer["sources"][0]["doc_id"] == doc_id

    assert client.delete(f"{API}/documents/{doc_id}", headers=headers).status_code == 200
    assert client.post(f"{API}/documents/ask", headers=headers, json=QUESTION).json()["results"] == []
    assert client.delete(f"{API}/documents/{doc_id}", headers=headers).status_code == 404


def test_answer_with_no_documents_is_not_grounded(client, make_user):
    _, headers = make_user()
    answer = client.post(f"{API}/documents/answer", headers=headers, json=QUESTION).json()
    assert answer["grounded"] is False
    assert answer["sources"] == []


def test_empty_file_is_rejected(client, make_user):
    _, headers = make_user()
    r = client.post(f"{API}/documents", headers=headers, files={"file": ("empty.txt", b"")})
    assert 400 <= r.status_code < 500


# ---------- privacy: users must never see each other's documents ----------
def test_users_cannot_see_each_others_documents(client, make_user):
    _, alice = make_user()
    _, bob = make_user()
    alice_doc = upload(client, alice)

    assert client.get(f"{API}/documents", headers=bob).json() == []

    # Bob has no documents: he must get nothing, not "search everything".
    assert client.post(f"{API}/documents/ask", headers=bob, json=QUESTION).json()["results"] == []

    # Bob naming Alice's document id must not work either.
    named = {**QUESTION, "doc_ids": [alice_doc]}
    assert client.post(f"{API}/documents/ask", headers=bob, json=named).json()["results"] == []
    refused = client.post(f"{API}/documents/answer", headers=bob, json=named).json()
    assert refused["grounded"] is False and refused["sources"] == []

    # Bob cannot delete Alice's document, and it is still there afterwards.
    assert client.delete(f"{API}/documents/{alice_doc}", headers=bob).status_code == 404
    assert len(client.get(f"{API}/documents", headers=alice).json()) == 1


def test_bobs_search_never_returns_alices_chunks(client, make_user):
    _, alice = make_user()
    _, bob = make_user()
    alice_doc = upload(client, alice)
    upload(client, bob, "bob.txt", b"Bob note about pancakes and syrup recipes.")

    hits = client.post(f"{API}/documents/ask", headers=bob, json={**QUESTION, "k": 10}).json()["results"]
    assert hits and all(h["doc_id"] != alice_doc for h in hits)