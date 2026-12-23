"""Small in-memory rate limiter. Counts reset when the server restarts."""
import threading
import time

_hits = {}
_lock = threading.Lock()


def allow(key, limit, window):
    """Record one attempt. Return False if `limit` was already reached in `window` seconds."""
    with _lock:
        now = time.monotonic()
        recent = [t for t in _hits.get(key, []) if now - t < window]
        allowed = len(recent) < limit
        if allowed:
            recent.append(now)
        _hits[key] = recent
        return allowed


def refund(key):
    """Remove the latest attempt (used when a login succeeds)."""
    with _lock:
        if _hits.get(key):
            _hits[key].pop()


def reset():
    with _lock:
        _hits.clear()