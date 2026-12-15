"""
Phase 8 tests: file reading (text + PDF) and /api/files/analyze.

Run from the project folder:  py -m pytest tests/test_phase8.py -v

These tests never call Gemini: run_feature is replaced with a fake, and the
only routes used are ones that read the upload in memory.
"""

import io
import sys
from pathlib import Path

import pytest
from pypdf import PdfWriter

# Make "import server" work when pytest is started from any folder.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import server  # noqa: E402


# =========================
# HELPERS
# =========================

@pytest.fixture
def client():
    server.app.config["TESTING"] = True
    with server.app.test_client() as test_client:
        yield test_client


@pytest.fixture
def logged_in(client):
    """A test client that is already signed in as a test user."""
    with client.session_transaction() as sess:
        sess["user"] = "phase8_test_user"
    return client


def upload(client, url, filename, content, action=None):
    """POST a file (and optional action) the same way the dashboard does."""
    data = {"file": (io.BytesIO(content), filename)}
    if action is not None:
        data["action"] = action
    return client.post(url, data=data, content_type="multipart/form-data")


@pytest.fixture
def fake_ai(monkeypatch):
    """Replace run_feature so no real AI call happens. Records how it was called."""
    calls = []

    def fake_run_feature(mode, text, **kwargs):
        calls.append({"mode": mode, "text": text, **kwargs})
        return {"ok": True, "result": "FAKE ANSWER"}

    monkeypatch.setattr(server, "run_feature", fake_run_feature)
    return calls


def blank_pdf_bytes():
    """A valid PDF with one empty page (no text), like a scanned document."""
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


# =========================
# /api/read-file: text files
# =========================

def test_read_text_file(logged_in):
    response = upload(logged_in, "/api/read-file", "notes.txt", b"hello ECHO")
    data = response.get_json()

    assert response.status_code == 200
    assert data["filename"] == "notes.txt"
    assert data["content"] == "hello ECHO"
    assert data["truncated"] is False


def test_read_code_file(logged_in):
    code = b"print('hi')\n"
    response = upload(logged_in, "/api/read-file", "hello.py", code)

    assert response.status_code == 200
    assert response.get_json()["content"] == "print('hi')"


def test_unsupported_type_rejected(logged_in):
    response = upload(logged_in, "/api/read-file", "virus.exe", b"MZ data")

    assert response.status_code == 400
    assert "Unsupported file type" in response.get_json()["error"]


def test_empty_file_rejected(logged_in):
    response = upload(logged_in, "/api/read-file", "empty.txt", b"")

    assert response.status_code == 400
    assert response.get_json()["error"] == "That file is empty."


def test_binary_file_rejected(logged_in):
    response = upload(logged_in, "/api/read-file", "data.txt", b"abc\x00\x01def")

    assert response.status_code == 400
    assert "text file" in response.get_json()["error"]


def test_non_utf8_file_rejected(logged_in):
    response = upload(logged_in, "/api/read-file", "latin.txt", b"\xff\xfe\xfa\xfb")

    assert response.status_code == 400
    assert "UTF-8" in response.get_json()["error"]


def test_no_file_rejected(logged_in):
    response = logged_in.post("/api/read-file", data={}, content_type="multipart/form-data")

    assert response.status_code == 400
    assert response.get_json()["error"] == "Choose a file to read."


def test_long_file_is_truncated(logged_in):
    too_long = b"a" * (server.MAX_INPUT_CHARS + 100)
    response = upload(logged_in, "/api/read-file", "long.txt", too_long)
    data = response.get_json()

    assert response.status_code == 200
    assert data["truncated"] is True
    assert len(data["content"]) == server.MAX_INPUT_CHARS


# =========================
# /api/read-file: PDFs
# =========================

def test_fake_pdf_rejected(logged_in):
    response = upload(logged_in, "/api/read-file", "fake.pdf", b"this is just text")

    assert response.status_code == 400
    assert "real PDF" in response.get_json()["error"]


def test_pdf_without_text_rejected(logged_in):
    response = upload(logged_in, "/api/read-file", "scan.pdf", blank_pdf_bytes())

    assert response.status_code == 400
    assert "No readable text" in response.get_json()["error"]


# =========================
# /api/files/analyze
# =========================

def test_analyze_summarize_default_action(logged_in, fake_ai):
    response = upload(logged_in, "/api/files/analyze", "notes.txt", b"some notes")
    data = response.get_json()

    assert response.status_code == 200
    assert data["action"] == "summarize"
    assert data["filename"] == "notes.txt"
    assert data["response"] == "FAKE ANSWER"
    assert data["truncated"] is False
    assert fake_ai[0]["mode"] == "summarize_notes"
    assert fake_ai[0]["text"] == "some notes"


def test_analyze_explain_code_file(logged_in, fake_ai):
    response = upload(
        logged_in, "/api/files/analyze", "app.py", b"print('hi')", action="explain"
    )

    assert response.status_code == 200
    assert response.get_json()["action"] == "explain"
    assert fake_ai[0]["mode"] == "explain_code"


def test_analyze_explain_refused_for_notes(logged_in, fake_ai):
    response = upload(
        logged_in, "/api/files/analyze", "notes.txt", b"plain notes", action="explain"
    )

    assert response.status_code == 400
    assert "code files" in response.get_json()["error"]
    assert fake_ai == []  # the AI was never called


def test_analyze_bad_action_rejected(logged_in, fake_ai):
    response = upload(
        logged_in, "/api/files/analyze", "notes.txt", b"plain notes", action="banana"
    )

    assert response.status_code == 400
    assert "Action must be" in response.get_json()["error"]
    assert fake_ai == []


def test_analyze_bad_file_never_reaches_ai(logged_in, fake_ai):
    response = upload(logged_in, "/api/files/analyze", "empty.txt", b"", action="summarize")

    assert response.status_code == 400
    assert response.get_json()["error"] == "That file is empty."
    assert fake_ai == []


def test_analyze_reports_truncation(logged_in, fake_ai):
    too_long = b"a" * (server.MAX_INPUT_CHARS + 100)
    response = upload(logged_in, "/api/files/analyze", "long.txt", too_long)

    assert response.status_code == 200
    assert response.get_json()["truncated"] is True


def test_analyze_ai_failure_returns_error(logged_in, monkeypatch):
    monkeypatch.setattr(
        server, "run_feature",
        lambda mode, text, **kwargs: {"ok": False, "error": "ECHO is unavailable."},
    )

    response = upload(logged_in, "/api/files/analyze", "notes.txt", b"some notes")

    assert response.status_code == 400
    assert response.get_json()["error"] == "ECHO is unavailable."


# =========================
# LOGIN REQUIRED
# =========================

@pytest.mark.parametrize("url", ["/api/read-file", "/api/files/analyze"])
def test_file_routes_require_login(client, url):
    response = upload(client, url, "notes.txt", b"hello")

    assert response.status_code == 401