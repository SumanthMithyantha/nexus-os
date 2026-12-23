"""
NEXUS OS - analytics storage layer (JSON files).

Owns three new stores:
    xp_log.json           -> every XP gain  {timestamp, amount, source}
    coding_sessions.json  -> coding timer   {sessions: [...], active: {...}|None}
    goals.json            -> monthly goals
    study_log.json        -> study topics   {timestamp, topic, minutes}

and READS your existing task store through get_tasks() (adapter, see below).
Everything is written atomically and guarded by a lock.
"""
import json
import os
import tempfile
import threading
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from db import get_db
import math
import re

# Anchor every path to the project folder, so it works no matter which
# directory the server is started from.
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = os.environ.get("NEXUS_DATA_DIR", str(BASE_DIR / "data"))
# Your dashboard tasks file (absolute path, so DATA_DIR is not prepended to it).
TASKS_FILE = os.environ.get(
    "NEXUS_TASKS_FILE",
        str(BASE_DIR / "tasks.json")
)

VALID_METRICS = ("coding_hours", "xp", "tasks", "study_topics", "manual")

MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")
MAX_SESSION_MINUTES = 1440  # 24 hours
MAX_GOAL_TARGET = 1_000_000
MAX_XP_ENTRY = 1000


def _clean_text(value, max_len, label, default=None):
    if value is None:
        if default is not None:
            return default
        raise ValueError(f"{label} is required")
    if not isinstance(value, str):
        raise ValueError(f"{label} must be text")
    text = CONTROL_CHARS_RE.sub("", value).strip()
    if not text:
        if default is not None:
            return default
        raise ValueError(f"{label} is required")
    return text[:max_len]


def _clean_number(value, label, minimum=None, maximum=None, allow_zero=False):
    if isinstance(value, bool):
        raise ValueError(f"{label} must be a number")
    num = float(value)
    if not math.isfinite(num):
        raise ValueError(f"{label} must be a finite number")
    if minimum is not None:
        if allow_zero and num < minimum:
            raise ValueError(f"{label} must be at least {minimum}")
        if not allow_zero and num <= minimum:
            raise ValueError(f"{label} must be greater than {minimum}")
    if maximum is not None and num > maximum:
        raise ValueError(f"{label} must be at most {maximum}")
    return num


def _clean_int(value, label, minimum=None, maximum=None):
    if isinstance(value, bool):
        raise ValueError(f"{label} must be a whole number")
    if isinstance(value, float) and not value.is_integer():
        raise ValueError(f"{label} must be a whole number")
    num = _clean_number(value, label, minimum=minimum, maximum=maximum, allow_zero=True)
    if isinstance(value, str) and not value.strip().lstrip("-").isdigit():
        raise ValueError(f"{label} must be a whole number")
    return int(num)

_lock = threading.RLock()


# --------------------------------------------------------------------------- #
# low-level helpers
# --------------------------------------------------------------------------- #
def _path(name):
    return os.path.join(DATA_DIR, name)


def _read(name, default):
    doc = get_db()["analytics"].find_one({"_id": name})
    if doc is None:
        return default
    return doc["data"]


def _write(name, data):
    get_db()["analytics"].replace_one(
        {"_id": name}, {"_id": name, "data": data}, upsert=True
    )


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


# --------------------------------------------------------------------------- #
# XP log
# --------------------------------------------------------------------------- #
def log_xp(amount, source="task", timestamp=None, username=None):
    """Call this everywhere your dashboard awards XP."""
    amount = _clean_int(amount, "amount", minimum=1, maximum=MAX_XP_ENTRY)
    source = _clean_text(source, 40, "source", default="manual")
    entry = {
        "timestamp": timestamp or now_iso(),
        "amount": amount,
        "source": source,
        "username": username,
    }
    with _lock:
        log = _read("xp_log.json", [])
        log.append(entry)
        _write("xp_log.json", log)
    return entry

def get_xp_log(username=None):
    log = _read("xp_log.json", [])
    if username is None:
        return log
    return [e for e in log if e.get("username") == username]


# --------------------------------------------------------------------------- #
# Coding sessions
# --------------------------------------------------------------------------- #
def _sessions_doc():
    doc = _read("coding_sessions.json", {})
    doc.setdefault("sessions", [])
    doc.setdefault("active", None)
    return doc


def get_sessions():
    return _sessions_doc()["sessions"]


def get_active_session():
    return _sessions_doc()["active"]


def start_session(topic="General"):
    """Start the timer. If one is already running, return it unchanged."""
    clean_topic = _clean_text(topic, 60, "topic", default="General")
    with _lock:
        doc = _sessions_doc()
        if doc["active"]:
            return doc["active"], False
        doc["active"] = {"topic": clean_topic, "start": now_iso()}
        _write("coding_sessions.json", doc)
        return doc["active"], True

def stop_session():
    """Stop the timer and save the session. Returns the session or None."""
    with _lock:
        doc = _sessions_doc()
        active = doc["active"]
        if not active:
            return None
        start = datetime.fromisoformat(active["start"])
        end = datetime.now()
        minutes = round(max((end - start).total_seconds(), 0) / 60, 1)
        session = {
            "topic": active["topic"],
            "start": active["start"],
            "end": end.isoformat(timespec="seconds"),
            "minutes": minutes,
        }
        doc["sessions"].append(session)
        doc["active"] = None
        _write("coding_sessions.json", doc)
        return session


def add_session(minutes, topic="General", end=None):
    """Manually log time you forgot to track."""
    minutes = _clean_number(
        minutes, "minutes", minimum=0, maximum=MAX_SESSION_MINUTES, allow_zero=False
    )
    clean_topic = _clean_text(topic, 60, "topic", default="General")
    end_dt = datetime.fromisoformat(end) if end else datetime.now()
    session = {
        "topic": clean_topic,
        "start": (end_dt - timedelta(minutes=minutes)).isoformat(timespec="seconds"),
        "end": end_dt.isoformat(timespec="seconds"),
        "minutes": round(minutes, 1),
    }
    with _lock:
        doc = _sessions_doc()
        doc["sessions"].append(session)
        _write("coding_sessions.json", doc)
    return session


# --------------------------------------------------------------------------- #
# Study log
# --------------------------------------------------------------------------- #
def log_study(topic, minutes=0, timestamp=None):
    """Call this when ECHO's complete_study_topic / complete_study_day runs."""
    entry = {
        "timestamp": timestamp or now_iso(),
        "topic": str(topic).strip()[:80] or "General",
        "minutes": float(minutes or 0),
    }
    with _lock:
        log = _read("study_log.json", [])
        log.append(entry)
        _write("study_log.json", log)
    return entry


def get_study_log():
    return _read("study_log.json", [])


# --------------------------------------------------------------------------- #
# Goals
# --------------------------------------------------------------------------- #
def get_goals():
    return _read("goals.json", [])


def add_goal(title, metric, target, month=None, progress=0):
    title = _clean_text(title, 80, "title")
    if metric not in VALID_METRICS:
        raise ValueError(f"metric must be one of {', '.join(VALID_METRICS)}")
    target = _clean_number(
        target, "target", minimum=0, maximum=MAX_GOAL_TARGET, allow_zero=False
    )
    if month is None or month == "":
        month = datetime.now().strftime("%Y-%m")
    elif not isinstance(month, str) or not MONTH_RE.match(month):
        raise ValueError("month must be YYYY-MM")
    progress = _clean_number(
        0 if progress is None else progress,
        "progress",
        minimum=0,
        maximum=MAX_GOAL_TARGET,
        allow_zero=True,
    )
    goal = {
        "id": uuid.uuid4().hex[:8],
        "title": title,
        "metric": metric,
        "target": target,
        "month": month,
        "progress": progress,  # only used by "manual" goals
    }
    with _lock:
        goals = get_goals()
        goals.append(goal)
        _write("goals.json", goals)
    return goal


def update_goal(goal_id, **fields):
    allowed = {"title", "target", "progress", "month", "metric"}
    with _lock:
        goals = get_goals()
        for goal in goals:
            if goal["id"] == goal_id:
                for key, value in fields.items():
                    if key not in allowed:
                        continue
                    if key == "title":
                        value = _clean_text(value, 80, "title")
                    elif key == "metric":
                        if value not in VALID_METRICS:
                            raise ValueError("invalid metric")
                    elif key == "month":
                        if not isinstance(value, str) or not MONTH_RE.match(value):
                            raise ValueError("month must be YYYY-MM")
                    elif key == "target":
                        value = _clean_number(
                            value, "target", minimum=0, maximum=MAX_GOAL_TARGET, allow_zero=False
                        )
                    elif key == "progress":
                        value = _clean_number(
                            value, "progress", minimum=0, maximum=MAX_GOAL_TARGET, allow_zero=True
                        )
                    goal[key] = value
                _write("goals.json", goals)
                return goal
    return None


def delete_goal(goal_id):
    with _lock:
        goals = get_goals()
        kept = [g for g in goals if g["id"] != goal_id]
        if len(kept) == len(goals):
            return False
        _write("goals.json", kept)
        return True


# --------------------------------------------------------------------------- #
# Tasks (READ-ONLY adapter for your existing dashboard task system)
# --------------------------------------------------------------------------- #
def _normalize_task(t):
    status = str(t.get("status", "")).lower()
    done = bool(t.get("completed", t.get("done", False))) or status in ("done", "completed", "complete")
    return {
        "title": t.get("title") or t.get("text") or t.get("name") or "Untitled",
        "username": t.get("username"),
        "completed": done,
        "completed_at": t.get("completed_at") or t.get("completedAt"),
        "created_at": t.get("created_at") or t.get("createdAt"),
        "category": t.get("category") or "General",
        "priority": str(t.get("priority") or "normal").lower(),
    }


def get_tasks(username=None):
    """
    ADAPTER: edit this if your tasks live somewhere else (SQLite, another path...).
    Pass username to get only that user's tasks.
    """
    raw = list(get_db()["tasks"].find({}, {"_id": 0}).sort("_id", 1))
    if isinstance(raw, dict):
        raw = raw.get("tasks", [])
    tasks = [_normalize_task(t) for t in raw if isinstance(t, dict)]
    if username is None:
        return tasks
    return [t for t in tasks if t["username"] == username]