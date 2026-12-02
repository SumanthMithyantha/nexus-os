
import json
import os

# Find the main NEXUS OS project folder.
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Location of ECHO's memory file.
DATA_DIR = os.path.join(BASE_DIR, "data")
MEMORY_FILE = os.path.join(DATA_DIR, "echo_memory.json")

# Maximum number of messages to remember per user.
MAX_HISTORY = 20


def load_memory():
    """Load all saved ECHO memory."""

    os.makedirs(DATA_DIR, exist_ok=True)

    if not os.path.exists(MEMORY_FILE):
        return {}

    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as file:
            return json.load(file)

    except (json.JSONDecodeError, OSError):
        return {}


def save_memory(memory):
    """Save ECHO memory to the JSON file."""

    os.makedirs(DATA_DIR, exist_ok=True)

    with open(MEMORY_FILE, "w", encoding="utf-8") as file:
        json.dump(memory, file, indent=4)


def get_user_memory(memory, username):
    """Create a user's memory structure if it doesn't exist."""

    if username not in memory:
        memory[username] = {}

    memory[username].setdefault("history", [])
    memory[username].setdefault("preferences", {})
    memory[username].setdefault("learning_progress", {})

    return memory[username]


def add_message(username, role, message):
    """Add a message to a user's conversation history."""

    memory = load_memory()
    user_memory = get_user_memory(memory, username)

    user_memory["history"].append({
        "role": role,
        "message": message
    })

    user_memory["history"] = user_memory["history"][-MAX_HISTORY:]

    save_memory(memory)


def get_history(username):
    """Return a user's conversation history."""

    memory = load_memory()
    user_memory = get_user_memory(memory, username)

    return user_memory["history"]


def save_preference(username, key, value):
    """Save a user's personal preference."""

    memory = load_memory()
    user_memory = get_user_memory(memory, username)

    user_memory["preferences"][key] = value

    save_memory(memory)


def get_preferences(username):
    """Return a user's saved preferences."""

    memory = load_memory()
    user_memory = get_user_memory(memory, username)

    return user_memory["preferences"]

def save_learning_progress(username, topic, status):
    """Save the learning status of a topic."""

    memory = load_memory()
    user_memory = get_user_memory(memory, username)

    user_memory["learning_progress"][topic] = status

    save_memory(memory)


def get_learning_progress(username):
    """Return a user's learning progress."""

    memory = load_memory()
    user_memory = get_user_memory(memory, username)

    return user_memory["learning_progress"]

def clear_history(username):
    """Clear conversation history without deleting preferences."""

    memory = load_memory()
    user_memory = get_user_memory(memory, username)

    user_memory["history"] = []

    save_memory(memory)
