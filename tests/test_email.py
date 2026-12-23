import email_routes
from server import app


def logged_in_client():
    client = app.test_client()
    account = {"username": "mailuser", "password": "test-password"}
    client.post("/signup", data=account)
    client.post("/login", data=account)
    return client


def test_email_verification_flow(monkeypatch):
    sent = []
    monkeypatch.setattr(email_routes, "send_email", lambda to, subject, body: sent.append(body))
    client = logged_in_client()

    assert client.post("/api/email", json={"email": "Me@Example.com", "password": "test-password"}).status_code == 200
    assert client.get("/api/email").get_json() == {"email": "me@example.com", "verified": False}

    link = sent[0].split()[-1]
    path = link[link.index("/verify-email/"):]
    assert client.get(path).status_code == 200
    assert client.get("/api/email").get_json()["verified"] is True


def test_changing_email_needs_the_password():
    client = logged_in_client()
    for extra in ({}, {"password": "wrong-password"}):
        body = {"email": "me@example.com", **extra}
        assert client.post("/api/email", json=body).status_code == 400
    assert client.get("/api/email").get_json()["email"] == ""


def test_bad_email_and_bad_link():
    client = logged_in_client()
    assert client.post("/api/email", json={"email": "not-an-email"}).status_code == 400
    assert client.get("/verify-email/abc").status_code == 400