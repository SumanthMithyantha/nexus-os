"""
One-shot AI features: summarize, explain, debug, refactor, generate, study.

These do NOT use chat history. Each call is a single request, so they are
cheap and predictable. Chat (with memory) stays in brain.py.
"""

import logging

from ai.brain import ECHO_PERSONALITY, style_instructions
from ai.gemini import ask_gemini
from ai.memory import add_message, get_preferences, save_learning_progress
from ai.prompts import COMMANDS, get_task_prompt

log = logging.getLogger(__name__)

# Keeps cost and request size under control.
MAX_INPUT_CHARS = 8000


def run_feature(mode, text, username=None, topic=None, label=None, style=None):
    """
    Run one AI feature.

    topic: only used by study_help, saved to the user's learning progress.
    label: optional short text shown in chat history instead of the full input
           (for example "Summarize my notes (44 characters)").
    style: the user's saved AI settings (tone and response_length), as in chat.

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

{style_instructions(style)}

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

    if username:
        try:
            # Record the exchange so the chat window (which loads history from
            # the server) shows it after a reload, and ECHO can answer follow-ups.
            add_message(username, "user", label or f"{COMMANDS[mode]} {text}")
            add_message(username, "echo", result)

            # Only record progress when a topic was explicitly provided.
            if topic and mode == "study_help":
                save_learning_progress(username, topic, "studied")
        except Exception:
            # The user still gets their result if saving memory fails.
            log.exception("Could not save '%s' exchange to memory", mode)

    return {"ok": True, "result": result}