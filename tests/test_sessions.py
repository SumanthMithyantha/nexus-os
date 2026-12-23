from werkzeug.security import generate_password_hash

import password_routes
from db import get_db
from server import app


def test_password_reset_signs_out_other_sessions(monkeypatch):
    sent = []
    monkeypatch.setattr(password_routes, "send_email", lambda to, subject, body: sent.append(body))
    get_db()["users"].insert_one({
        "username": "sessionuser",
        "password": generate_password_hash("old-password"),
        "email": "me@example.com",
        "email_verified": True,
    })
    old = app.test_client()
    old.post("/login", data={"username": "sessionuser", "password": "old-password"})
    assert old.get("/api/tasks").status_code == 200

    other = app.test_client()
    other.post("/api/password/forgot", json={"email": "me@example.com"})
    token = sent[0].split("/reset-password/")[1].strip()
    other.post("/api/password/reset", json={"token": token, "password": "new-password"})

    assert old.get("/api/tasks").status_code == 401
    old.post("/login", data={"username": "sessionuser", "password": "new-password"})
    assert old.get("/api/tasks").status_code == 200
