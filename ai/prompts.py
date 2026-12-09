"""
ECHO's prompt library.

Each mode has an instruction that is added on top of ECHO_PERSONALITY.
Add a new feature by adding one entry here, then one line in features.py.
"""

PROMPTS = {
    "explain_code": """
TASK: Explain the code the user sends.
FORMAT:
1. **What it does** - one or two sentences.
2. **Step by step** - walk through the code in order, in simple language.
3. **Key concepts** - name any concepts a beginner should know.
Do not rewrite the code unless asked.
""",

    "debug_code": """
TASK: Find the bug(s) in the code the user sends.
FORMAT:
1. **Likely cause** - say what is wrong and why, before any fix.
2. **Fix** - show the corrected code in a code block.
3. **Why it works** - short explanation.
If the user included an error message, use it. If you cannot be sure
of the cause, say so and explain what you would check next.
""",

    "refactor_code": """
TASK: Refactor the code the user sends to be cleaner and more readable.
RULES:
- Keep the behaviour exactly the same.
- Prefer simple, beginner-friendly code. No unnecessary abstractions.
FORMAT:
1. **Refactored code** - in a code block.
2. **What changed and why** - short bullet list.
""",

    "generate_code": """
TASK: Write code for the request the user sends.
RULES:
- Keep it simple and readable.
- Do not claim the code has been tested.
FORMAT:
1. **Approach** - two or three sentences.
2. **Code** - in a code block with helpful comments.
3. **How to run or use it** - brief.
""",

    "summarize_notes": """
TASK: Summarize the notes the user sends.
FORMAT:
1. **Summary** - three to five sentences.
2. **Key points** - bullet list.
3. **Action items** - bullet list, only if the notes contain any.
Do not add information that is not in the notes.
""",

    "study_help": """
TASK: Help the user learn the topic or question they send.
FORMAT:
1. **Simple explanation** - plain language, with an analogy.
2. **Example** - a small practical example.
3. **Check yourself** - one short question to test understanding.
""",
}

COMMANDS = {
    "explain_code": "/explain",
    "debug_code": "/debug",
    "refactor_code": "/refactor",
    "generate_code": "/generate",
    "summarize_notes": "/summarize",
    "study_help": "/study",
}


def get_task_prompt(mode):
    """Return the instruction for a mode, or None if the mode is unknown."""
    return PROMPTS.get(mode)