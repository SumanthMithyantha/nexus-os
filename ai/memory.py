"""
ECHO's memory: conversation history, preferences and learning progress.

Stored in data/echo_memory.json. Writes are atomic and protected by a lock,
so two quick requests can't overwrite each other or leave a half-written file.
"""

import json
import os
import tempfile
import threading

# Find the main NEXUS OS project folder.
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Location of ECHO's memory file.
DATA_DIR = os.path.join(BASE_DIR, "data")
MEMORY_FILE = os.path.join(DATA_DIR, "echo_memory.json")

# Maximum number of messages stored per user (what the chat window can show).
# ECHO sends only the most recent few to Gemini; see CONTEXT_MESSAGES in brain.py.
MAX_HISTORY = 100

# Longest single message kept in memory (keeps the file small).
MAX_STORED_CHARS = 8000

# One lock for every read-modify-write of the memory file.
_lock = threading.RLock()


def load_memory():
    """Load all saved ECHO memory."""

    os.makedirs(DATA_DIR, exist_ok=True)

    if not os.path.exists(MEMORY_FILE):
        return {}

    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as file:
            return json.load(file)

    except json.JSONDecodeError:
        # Keep the broken file as a backup instead of silently wiping it
        # the next time we save.
        backup = MEMORY_FILE + ".corrupt"
        try:
            os.replace(MEMORY_FILE, backup)
        except OSError:
            pass
        return {}

    except OSError:
        return {}


def save_memory(memory):
    """Save ECHO memory atomically (write to a temp file, then swap it in)."""

    os.makedirs(DATA_DIR, exist_ok=True)

    fd, tmp_path = tempfile.mkstemp(dir=DATA_DIR, prefix=".echo_memory.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(memory, file, indent=4, ensure_ascii=False)
        os.replace(tmp_path, MEMORY_FILE)
    except BaseException:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise


def get_user_memory(memory, username):
    """Create a user's memory structure if it doesn't exist."""

    if username not in memory:
        memory[username] = {}

    memory[username].setdefault("history", [])
    memory[username].setdefault("preferences", {})
    memory[username].setdefault("learning_progress", {})
    memory[username].setdefault("study_plans", [])

    return memory[username]


def add_message(username, role, message):
    """Add a message to a user's conversation history."""

    if len(message) > MAX_STORED_CHARS:
        message = message[:MAX_STORED_CHARS] + " …[truncated]"

    with _lock:
        memory = load_memory()
        user_memory = get_user_memory(memory, username)

        user_memory["history"].append({
            "role": role,
            "message": message
        })

        user_memory["history"] = user_memory["history"][-MAX_HISTORY:]

        save_memory(memory)


def remove_last_message(username, role):
    """Remove the newest history message if it has the given role.

    Used when an AI request fails, so the user's unanswered message
    doesn't stay in memory as an orphan.
    """

    with _lock:
        memory = load_memory()
        user_memory = get_user_memory(memory, username)

        history = user_memory["history"]

        if history and history[-1]["role"] == role:
            history.pop()
            save_memory(memory)


def get_history(username):
    """Return a user's conversation history."""

    with _lock:
        memory = load_memory()
        return get_user_memory(memory, username)["history"]


def save_preference(username, key, value):
    """Save a user's personal preference."""

    with _lock:
        memory = load_memory()
        user_memory = get_user_memory(memory, username)

        user_memory["preferences"][key] = value

        save_memory(memory)


def get_preferences(username):
    """Return a user's saved preferences."""

    with _lock:
        memory = load_memory()
        return get_user_memory(memory, username)["preferences"]


def save_learning_progress(username, topic, status):
    """Save the learning status of a topic."""

    with _lock:
        memory = load_memory()
        user_memory = get_user_memory(memory, username)

        user_memory["learning_progress"][topic] = status

        save_memory(memory)


def get_learning_progress(username):
    """Return a user's learning progress."""

    with _lock:
        memory = load_memory()
        return get_user_memory(memory, username)["learning_progress"]


def save_study_plan(username, plan):
    """Save a study plan with progress tracking."""

    study_plan = {
        "plan": plan,
        "completed_days": [],
        "completed_topics": []
    }

    with _lock:
        memory = load_memory()
        user_memory = get_user_memory(memory, username)

        user_memory["study_plans"].append(study_plan)

        save_memory(memory)


def get_study_plans(username):
    """Return a user's saved study plans."""

    with _lock:
        memory = load_memory()
        return get_user_memory(memory, username)["study_plans"]


def get_latest_study_progress(username):
    """Return progress from the latest saved study plan."""

    study_plans = get_study_plans(username)

    if not study_plans or not isinstance(study_plans[-1], dict):
        return None

    latest_plan = study_plans[-1]

    return {
        "plan": latest_plan["plan"],
        "completed_days": latest_plan["completed_days"],
        "completed_topics": latest_plan["completed_topics"]
    }


def complete_study_day(username, day):
    """Mark a day as completed in the latest study plan."""

    with _lock:
        memory = load_memory()
        user_memory = get_user_memory(memory, username)
        study_plans = user_memory["study_plans"]

        if not study_plans or not isinstance(study_plans[-1], dict):
            return False

        latest_plan = study_plans[-1]

        if day not in latest_plan["completed_days"]:
            latest_plan["completed_days"].append(day)

        save_memory(memory)
        return True


def complete_study_topic(username, topic):
    """Mark a topic as completed in the latest study plan."""

    with _lock:
        memory = load_memory()
        user_memory = get_user_memory(memory, username)
        study_plans = user_memory["study_plans"]

        if not study_plans or not isinstance(study_plans[-1], dict):
            return False

        latest_plan = study_plans[-1]

        if topic not in latest_plan["completed_topics"]:
            latest_plan["completed_topics"].append(topic)

        save_memory(memory)
        return True


def clear_history(username):
    """Clear conversation history without deleting preferences."""

    with _lock:
        memory = load_memory()
        user_memory = get_user_memory(memory, username)

        user_memory["history"] = []

        save_memory(memory)


def set_history(username, history):
    """Replace a user's conversation history (used to undo saving when chat history is off)."""

    with _lock:
        memory = load_memory()
        user_memory = get_user_memory(memory, username)

        user_memory["history"] = history[-MAX_HISTORY:]

        save_memory(memory)