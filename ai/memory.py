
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
    """Load saved conversations from the JSON file."""

    os.makedirs(DATA_DIR, exist_ok=True)

    if not os.path.exists(MEMORY_FILE):
        return {}

    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as file:
            return json.load(file)

    except (json.JSONDecodeError, OSError):
        return {}


def save_memory(memory):
    """Save conversations to the JSON file."""

    os.makedirs(DATA_DIR, exist_ok=True)

    with open(MEMORY_FILE, "w", encoding="utf-8") as file:
        json.dump(memory, file, indent=4)


def add_message(username, role, message):
    """Add a message to a user's conversation history."""

    memory = load_memory()

    if username not in memory:
        memory[username] = []

    memory[username].append({
        "role": role,
        "message": message
    })

    # Keep only the latest 20 messages.
    memory[username] = memory[username][-MAX_HISTORY:]

    save_memory(memory)


def get_history(username):
    """Return a user's conversation history."""

    memory = load_memory()

    return memory.get(username, [])


def clear_history(username):
    """Clear a user's conversation history."""

    memory = load_memory()
    memory[username] = []

    save_memory(memory)
