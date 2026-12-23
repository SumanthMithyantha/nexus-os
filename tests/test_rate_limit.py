from server import app


def test_login_blocks_after_five_wrong_passwords():
    client = app.test_client()
    bad = {"username": "nobody", "password": "wrong-password"}
    for _ in range(5):
        assert client.post("/login", data=bad).status_code == 401
    assert client.post("/login", data=bad).status_code == 429


def test_signup_is_limited():
    client = app.test_client()
    bad = {"username": "x", "password": "123456"}
    for _ in range(10):
        assert client.post("/signup", data=bad).status_code == 400
    assert client.post("/signup", data=bad).status_code == 429

def test_ai_requests_are_limited():
    client = app.test_client()
    account = {"username": "limituser", "password": "test-password"}
    client.post("/signup", data=account)
    client.post("/login", data=account)

    # Empty messages are rejected before Gemini is called, so this uses no quota.
    for _ in range(10):
        assert client.post("/api/chat", json={"message": ""}).status_code == 400
    assert client.post("/api/chat", json={"message": ""}).status_code == 429
