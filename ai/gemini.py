import logging
import os
import time

from dotenv import load_dotenv

load_dotenv()

log = logging.getLogger(__name__)

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")


def _number_from_env(name, default):
    """Read a number from the environment, falling back to the default."""
    try:
        return float(os.getenv(name, default))
    except ValueError:
        return float(default)


# How long to wait for Gemini before giving up on one attempt.
TIMEOUT_SECONDS = _number_from_env("GEMINI_TIMEOUT", 30)

# Temporary problems (rate limit, overloaded, timeout) get one more try.
MAX_RETRIES = 1
RETRY_DELAY_SECONDS = 1.5
TRANSIENT_STATUS_CODES = {429, 500, 502, 503, 504}

_client = None


def _get_client():
    """Create the Gemini client on first use, so the app starts without a key."""
    global _client
    if _client is None:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set")

        from google import genai
        from google.genai import types

        _client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=int(TIMEOUT_SECONDS * 1000)),
        )
    return _client


def _is_transient(error):
    """True for errors that are worth one retry (not for bad keys or bad requests)."""
    if getattr(error, "code", None) in TRANSIENT_STATUS_CODES:
        return True

    name = type(error).__name__.lower()
    return (
        isinstance(error, (TimeoutError, ConnectionError))
        or "timeout" in name
        or "connect" in name
    )


def _generate(client, prompt):
    """One call to Gemini. prompt is a string or {"system_instruction", "contents"}."""
    if isinstance(prompt, dict):
        return client.models.generate_content(
            model=MODEL,
            contents=prompt["contents"],
            config={
                "system_instruction": prompt["system_instruction"]
            }
        )

    return client.models.generate_content(
        model=MODEL,
        contents=prompt
    )


def ask_gemini(prompt):
    """Send a prompt or structured conversation to Gemini."""

    retries_used = 0

    while True:
        try:
            client = _get_client()
            response = _generate(client, prompt)

            answer = (response.text or "").strip()

            if not answer:
                raise RuntimeError("Gemini returned an empty response.")

            return answer

        except Exception as error:
            if retries_used < MAX_RETRIES and _is_transient(error):
                retries_used += 1
                log.warning(
                    "Gemini request failed (%s). Retrying (%d/%d)...",
                    error, retries_used, MAX_RETRIES
                )
                time.sleep(RETRY_DELAY_SECONDS)
                continue

            log.exception("Gemini request failed")
            raise