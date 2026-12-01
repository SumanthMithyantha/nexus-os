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
    """Send a prompt or structured conversation to Gemini."""

    try:
        client = _get_client()

        if isinstance(prompt, dict):
            response = client.models.generate_content(
                model=MODEL,
                contents=prompt["contents"],
                config={
                    "system_instruction": prompt["system_instruction"]
                }
            )
        else:
            response = client.models.generate_content(
                model=MODEL,
                contents=prompt
            )

        answer = (response.text or "").strip()

        if not answer:
            raise RuntimeError("Gemini returned an empty response.")

        return answer

    except Exception:
        log.exception("Gemini request failed")
        raise
