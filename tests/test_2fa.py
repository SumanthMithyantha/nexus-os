import time

import pyotp

import twofa_routes
from db import get_db
from server import app


def make_client(username="twofauser", password="test-password"):
    client = app.test_client()
    creds = {"username": username, "password": password}
    client.post("/signup", data=creds)
    assert client.post("/login", data=creds).status_code == 302
    return client, creds


def freeze_clock(monkeypatch):
    clock = [float((int(time.time()) // 30) * 30 + 15)]
    monkeypatch.setattr(twofa_routes.time, "time", lambda: clock[0])
    return clock


def enable_2fa(client, clock):
    setup = client.post("/api/2fa/setup")
    assert setup.status_code == 200
    secret = setup.get_json()["secret"]
    assert setup.get_json()["qr"].startswith("data:image/svg+xml")

    assert client.post("/api/2fa/enable", json={"code": "000000"}).status_code == 400
    code = pyotp.TOTP(secret).at(clock[0])
    assert client.post("/api/2fa/enable", json={"code": code}).status_code == 200
    return secret, code


def test_2fa_status_requires_login():
    assert app.test_client().get("/api/2fa/status").status_code == 401


def test_setup_enable_export_hides_secrets(monkeypatch):
    clock = freeze_clock(monkeypatch)
    client, _ = make_client()

    assert client.get("/api/2fa/status").get_json() == {"enabled": False}
    secret, _ = enable_2fa(client, clock)
    assert client.get("/api/2fa/status").get_json() == {"enabled": True}

    user = get_db()["users"].find_one({"username": "twofauser"})
    assert user["totp_secret"] == secret
    assert "totp_pending_secret" not in user

    exported = client.get("/api/export").get_json()["account"]
    assert "totp_secret" not in exported
    assert "totp_pending_secret" not in exported
    assert "totp_last_counter" not in exported


def test_login_requires_2fa_and_blocks_replay(monkeypatch):
    clock = freeze_clock(monkeypatch)
    client, creds = make_client()
    secret, used_code = enable_2fa(client, clock)

    client.get("/logout")
    res = client.post("/login", data=creds)
    assert res.status_code == 302 and res.headers["Location"].endswith("/2fa")
    assert client.get("/api/tasks").status_code == 401

    assert client.post("/2fa", data={"code": "000000"}).status_code == 401
    # Replay of the code used during enable must fail.
    assert client.post("/2fa", data={"code": used_code}).status_code == 401

    clock[0] += 30
    next_code = pyotp.TOTP(secret).at(clock[0])
    ok = client.post("/2fa", data={"code": next_code})
    assert ok.status_code == 302 and ok.headers["Location"].endswith("/")
    assert client.get("/api/tasks").status_code == 200

    # Replaying that same login code must also fail.
    client.get("/logout")
    assert client.post("/login", data=creds).headers["Location"].endswith("/2fa")
    assert client.post("/2fa", data={"code": next_code}).status_code == 401


def test_pending_2fa_expires(monkeypatch):
    clock = freeze_clock(monkeypatch)
    client, creds = make_client()
    enable_2fa(client, clock)

    client.get("/logout")
    assert client.post("/login", data=creds).headers["Location"].endswith("/2fa")
    clock[0] += twofa_routes.PENDING_MAX_AGE + 1
    res = client.get("/2fa")
    assert res.status_code == 302 and res.headers["Location"].endswith("/login")


def test_disable_requires_password_and_code(monkeypatch):
    clock = freeze_clock(monkeypatch)
    client, creds = make_client()
    secret, _ = enable_2fa(client, clock)

    clock[0] += 30
    code = pyotp.TOTP(secret).at(clock[0])
    assert client.post("/api/2fa/disable", json={"password": "wrong", "code": code}).status_code == 400
    assert client.post("/api/2fa/disable", json={"password": creds["password"], "code": "000000"}).status_code == 400
    assert client.post("/api/2fa/disable", json={"password": creds["password"], "code": code}).status_code == 200
    assert client.get("/api/2fa/status").get_json() == {"enabled": False}

    client.get("/logout")
    res = client.post("/login", data=creds)
    assert res.status_code == 302 and res.headers["Location"].endswith("/")


def test_2fa_login_rate_limit(monkeypatch):
    clock = freeze_clock(monkeypatch)
    client, creds = make_client()
    enable_2fa(client, clock)

    client.get("/logout")
    client.post("/login", data=creds)
    for _ in range(5):
        assert client.post("/2fa", data={"code": "000000"}).status_code == 401
    assert client.post("/2fa", data={"code": "000000"}).status_code == 429

def test_recovery_code_logs_in_once(monkeypatch):
    clock = freeze_clock(monkeypatch)
    client, creds = make_client()
    secret = client.post("/api/2fa/setup").get_json()["secret"]
    code = pyotp.TOTP(secret).at(clock[0])
    codes = client.post("/api/2fa/enable", json={"code": code}).get_json()["recovery_codes"]
    assert len(codes) == 8
    assert "totp_recovery" not in client.get("/api/export").get_json()["account"]

    client.get("/logout")
    client.post("/login", data=creds)
    assert client.post("/2fa", data={"code": codes[0]}).status_code == 302
    client.get("/logout")
    client.post("/login", data=creds)
    assert client.post("/2fa", data={"code": codes[0]}).status_code == 401
