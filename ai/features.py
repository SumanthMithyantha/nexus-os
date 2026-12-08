"""
One-shot AI features: summarize, explain, debug, refactor, generate, study.

These do NOT use chat history. Each call is a single request, so they are
cheap and predictable. Chat (with memory) stays in brain.py.
"""

import logging

from ai.brain import ECHO_PERSONALITY
from ai.gemini import ask_gemini
from ai.memory import get_preferences, save_learning_progress
from ai.prompts import get_task_prompt

log = logging.getLogger(__name__)

# Keeps cost and request size under control.
MAX_INPUT_CHARS = 8000


def run_feature(mode, text, username=None, topic=None):
    """
    Run one AI feature.

    Returns a dict:
        {"ok": True,  "result": "..."}
        {"ok": False, "error": "..."}
    """

    task = get_task_prompt(mode)
    if task is None:
        return {"ok": False, "error": f"Unknown mode: {mode}"}

    if not text or not text.strip():
        return {"ok": False, "error": "Please send some text or code."}

    if len(text) > MAX_INPUT_CHARS:
        return {
            "ok": False,
            "error": f"Input is too long (max {MAX_INPUT_CHARS} characters).",
        }

    # Add the user's saved preferences, if we know who they are.
    preferences_text = ""
    if username:
        prefs = get_preferences(username)
        preferences_text = "\n".join(f"- {k}: {v}" for k, v in prefs.items())

    system_instruction = f"""
{ECHO_PERSONALITY}

USER PREFERENCES:
{preferences_text if preferences_text else "No saved preferences yet."}

{task}
"""

    try:
        result = ask_gemini({
            "system_instruction": system_instruction,
            "contents": text,
        })
    except Exception:
        log.exception("Feature '%s' failed", mode)
        return {
            "ok": False,
            "error": "ECHO couldn't reach its AI service just now. Try again in a moment.",
        }

    # Only record progress when a topic was explicitly provided.
    if username and topic and mode == "study_help":
        save_learning_progress(username, topic, "studied")

    return {"ok": True, "result": result}