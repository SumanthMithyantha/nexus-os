from werkzeug.security import check_password_hash, generate_password_hash

import password_routes
from db import get_db
from server import app


def add_user(email="me@example.com", verified=True):
    user = {
        "username": "resetuser",
        "password": generate_password_hash("old-password"),
        "email": email,
        "email_verified": verified,
    }
    get_db()["users"].insert_one(user)
    return user


def request_reset_token(client, monkeypatch, email="me@example.com"):
    sent = []
    monkeypatch.setattr(password_routes, "send_email", lambda to, subject, body: sent.append(body))
    res = client.post("/api/password/forgot", json={"email": email})
    assert res.status_code == 200
    token = sent[0].split("/reset-password/")[1].strip()
    return token


def test_reset_changes_password_and_link_works_once(monkeypatch):
    add_user()
    client = app.test_client()

    token = request_reset_token(client, monkeypatch)
    assert client.get(f"/reset-password/{token}").status_code == 200

    body = {"token": token, "password": "new-password"}
    assert client.post("/api/password/reset", json=body).status_code == 200
    user = get_db()["users"].find_one({"username": "resetuser"})
    assert check_password_hash(user["password"], "new-password")

    assert client.get(f"/reset-password/{token}").status_code == 400
    assert client.post("/api/password/reset", json=body).status_code == 400


def test_unknown_email_sends_nothing(monkeypatch):
    sent = []
    monkeypatch.setattr(password_routes, "send_email", lambda to, subject, body: sent.append(body))
    client = app.test_client()

    assert client.post("/api/password/forgot", json={"email": "no@example.com"}).status_code == 200
    assert sent == []


def test_unverified_email_sends_nothing(monkeypatch):
    sent = []
    monkeypatch.setattr(password_routes, "send_email", lambda to, subject, body: sent.append(body))
    add_user(verified=False)
    client = app.test_client()

    assert client.post("/api/password/forgot", json={"email": "me@example.com"}).status_code == 200
    assert sent == []


def test_invalid_and_expired_tokens_return_400(monkeypatch):
    user = add_user()
    client = app.test_client()

    assert client.get("/reset-password/not-a-real-token").status_code == 400
    assert client.post("/api/password/reset", json={"token": "not-a-real-token", "password": "new-password"}).status_code == 400

    with app.app_context():
        expired = password_routes._serializer().dumps({
            "username": user["username"],
            "key": password_routes._fingerprint(user),
        })
    monkeypatch.setattr(password_routes, "LINK_MAX_AGE", -1)
    assert client.get(f"/reset-password/{expired}").status_code == 400
    assert client.post("/api/password/reset", json={"token": expired, "password": "new-password"}).status_code == 400


def test_password_length_validation(monkeypatch):
    add_user()
    client = app.test_client()
    token = request_reset_token(client, monkeypatch)

    assert client.post("/api/password/reset", json={"token": token, "password": "short"}).status_code == 400
    assert client.post("/api/password/reset", json={"token": token, "password": "x" * 129}).status_code == 400

    user = get_db()["users"].find_one({"username": "resetuser"})
    assert check_password_hash(user["password"], "old-password")


def test_forgot_password_rate_limit(monkeypatch):
    monkeypatch.setattr(password_routes, "send_email", lambda to, subject, body: None)
    client = app.test_client()

    for _ in range(5):
        assert client.post("/api/password/forgot", json={"email": "no@example.com"}).status_code == 200
    assert client.post("/api/password/forgot", json={"email": "no@example.com"}).status_code == 429


def test_reset_password_rate_limit():
    client = app.test_client()

    for _ in range(10):
        assert client.post("/api/password/reset", json={"token": "bad", "password": "new-password"}).status_code == 400
    assert client.post("/api/password/reset", json={"token": "bad", "password": "new-password"}).status_code == 429


def test_forgot_password_page():
    client = app.test_client()
    assert client.get("/forgot-password").status_code == 200