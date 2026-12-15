"""
File reading for ECHO (Phase 8).

Files are read in memory and never saved to disk.
Supports text/code files and PDFs.
"""

import re
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader
from werkzeug.utils import secure_filename

# File types ECHO can read.
TEXT_EXTENSIONS = {".txt", ".md", ".py", ".html", ".css", ".js", ".json", ".csv"}
PDF_EXTENSIONS = {".pdf"}
SUPPORTED_EXTENSIONS = TEXT_EXTENSIONS | PDF_EXTENSIONS

# Only the first pages of a PDF are read, so huge PDFs can't slow the server down.
MAX_PDF_PAGES = 50

# Control characters except tab, newline and carriage return (code needs those).
CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class FileReadError(Exception):
    """The file can't be read. The message is safe to show to the user."""


def _decode_text(raw):
    """Decode a text/code file as UTF-8."""
    # A NUL byte means this is a binary file, not text.
    if b"\x00" in raw:
        raise FileReadError("That doesn't look like a text file.")

    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        raise FileReadError("The file must be UTF-8 text.")


def _extract_pdf_text(raw, max_chars):
    """
    Pull the text out of a PDF.
    Returns (text, page_limited). page_limited is True when the PDF has more
    than MAX_PDF_PAGES pages, so only the first ones were read.
    """
    # Real PDFs start with %PDF. This catches files that were just renamed.
    if not raw.startswith(b"%PDF"):
        raise FileReadError("That doesn't look like a real PDF file.")

    try:
        reader = PdfReader(BytesIO(raw))

        if reader.is_encrypted:
            raise FileReadError("That PDF is password-protected.")

        page_limited = len(reader.pages) > MAX_PDF_PAGES
        parts = []
        total = 0

        for page in reader.pages[:MAX_PDF_PAGES]:
            page_text = page.extract_text() or ""
            parts.append(page_text)
            total += len(page_text)
            if total > max_chars:
                break  # enough text already, no need to read more pages

    except FileReadError:
        raise
    except Exception:
        raise FileReadError("Couldn't read that PDF. The file may be damaged.")

    return "\n\n".join(parts), page_limited


def read_upload(upload, max_chars):
    """
    Read an uploaded file (from request.files) and return:
    {"filename": "...", "content": "...", "truncated": False}

    Raises FileReadError with a friendly message if anything is wrong.
    """
    if upload is None or not upload.filename:
        raise FileReadError("Choose a file to read.")

    filename = secure_filename(upload.filename)
    extension = Path(filename).suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        allowed = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise FileReadError(f"Unsupported file type. Allowed: {allowed}.")

    raw = upload.read()
    is_pdf = extension in PDF_EXTENSIONS

    if is_pdf:
        text, page_limited = _extract_pdf_text(raw, max_chars)
    else:
        text, page_limited = _decode_text(raw), False

    text = CONTROL_CHARS_RE.sub("", text).strip()

    if not text:
        if is_pdf:
            raise FileReadError(
                "No readable text found in that PDF. It may be a scanned document (images only)."
            )
        raise FileReadError("That file is empty.")

    # Keep the result within what the AI tools accept.
    truncated = page_limited or len(text) > max_chars
    text = text[:max_chars]

    return {"filename": filename, "content": text, "truncated": truncated}