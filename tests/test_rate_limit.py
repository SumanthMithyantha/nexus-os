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