import pytest

from server import app


@pytest.mark.parametrize("headers, expected", [
    ({}, 401),
    ({"Sec-Fetch-Site": "same-origin"}, 401),
    ({"Sec-Fetch-Site": "cross-site"}, 403),
    ({"Origin": "http://localhost"}, 401),
    ({"Origin": "http://evil.example"}, 403),
])
def test_cross_site_protection(headers, expected):
    response = app.test_client().post("/api/tasks", headers=headers)
    assert response.status_code == expected