import logging
import os

from dotenv import load_dotenv

load_dotenv()

log = logging.getLogger(__name__)

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

_client = None


def _get_client():
    """Create the Gemini client on first use, so the app starts without a key."""
    global _client
    if _client is None:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set")

        from google import genai
        _client = genai.Client(api_key=api_key)
    return _client


def ask_gemini(prompt):
    """Send a prompt to Gemini and return the AI response."""
    try:
        response = _get_client().models.generate_content(
            model=MODEL,
            contents=prompt,
        )
        return (response.text or "").strip() or "I don't have an answer for that. Try rephrasing."

    except RuntimeError as error:
        log.error("ECHO is not configured: %s", error)
        return "ECHO isn't set up yet. Add GEMINI_API_KEY to the .env file and restart the server."

    except Exception:
        log.exception("Gemini request failed")
        return "ECHO couldn't reach its AI service just now. Try again in a moment."
