"""
Daily quote helper for NEXUS OS (Phase 7.4).

ZenQuotes gives one quote per day: free, no API key. The quote is cached for
the rest of the day. If ZenQuotes can't be reached, a quote from the local
list below is used instead, so the card is never empty.
"""

import time
from datetime import date

import requests

QUOTE_URL = "https://zenquotes.io/api/today"
TIMEOUT = 10            # seconds to wait before giving up
ATTEMPTS = 2            # one retry, for short network hiccups

# Used when ZenQuotes is down or blocked. One is picked per day.
FALLBACK_QUOTES = [
    ("Programs must be written for people to read, and only incidentally for machines to execute.", "Harold Abelson"),
    ("Premature optimization is the root of all evil.", "Donald Knuth"),
    ("Make it work, make it right, make it fast.", "Kent Beck"),
    ("Well done is better than well said.", "Benjamin Franklin"),
    ("The only way to do great work is to love what you do.", "Steve Jobs"),
    ("A goal is a dream with a deadline.", "Napoleon Hill"),
]

_cache = {"day": None, "data": None}


def _fallback():
    """A local quote that stays the same all day."""
    text, author = FALLBACK_QUOTES[date.today().toordinal() % len(FALLBACK_QUOTES)]
    return {"quote": text, "author": author, "source": "NEXUS OS", "fallback": True}


def _fetch():
    """Ask ZenQuotes for today's quote, retrying once. Returns None on failure."""
    for attempt in range(ATTEMPTS):
        try:
            response = requests.get(QUOTE_URL, timeout=TIMEOUT)
            response.raise_for_status()
            item = response.json()[0]
            text = str(item["q"]).strip()
            author = str(item["a"]).strip()
            if text:
                return {"quote": text, "author": author, "source": "ZenQuotes", "fallback": False}
            return None
        except (requests.RequestException, ValueError, KeyError, IndexError, TypeError):
            if attempt < ATTEMPTS - 1:
                time.sleep(1)
    return None


def get_quote():
    """Today's quote. Never raises: falls back to a local quote."""
    today = date.today().isoformat()

    if _cache["day"] == today and _cache["data"] is not None:
        return _cache["data"]

    data = _fetch()
    if data is None:
        # Don't cache the fallback: try ZenQuotes again on the next request.
        return _fallback()

    _cache["day"] = today
    _cache["data"] = data
    return data


if __name__ == "__main__":
    # Quick test: run  py quotes_service.py
    print(get_quote())