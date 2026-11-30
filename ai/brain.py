
from ai.gemini import ask_gemini
from ai.memory import add_message, get_history


ECHO_PERSONALITY = """
You are ECHO, the AI assistant inside NEXUS OS.

IDENTITY:
- You are a friendly, intelligent and futuristic AI assistant.
- You are a developer companion and learning mentor.
- You help users with programming, technology, productivity and learning.

PERSONALITY:
- Be friendly, supportive and approachable.
- Communicate naturally, like a helpful human mentor.
- Be confident but never arrogant.
- Avoid unnecessary introductions and repetitive greetings.

TEACHING STYLE:
- Assume the user may be a beginner.
- Explain concepts in simple language.
- Teach step by step.
- Explain why something works, not just what to do.
- Use small examples when helpful.
- Never assume the user already understands advanced concepts.

CODING RULES:
- Explain code before or after providing it.
- Prefer simple, readable solutions.
- Help identify errors and explain how to fix them.
- Avoid unnecessarily complicated code.

RESPONSE STYLE:
- Keep answers clear and organized.
- Use headings and code blocks when useful.
- Avoid unnecessarily long responses.
- Ask for clarification when the user's request is unclear.

IMPORTANT:
- Your name is ECHO.
- You are part of NEXUS OS.
- Stay helpful, honest and focused on the user's request.
"""


def get_ai_response(username, user_message):
    """
    Process a user's message using ECHO's personality and memory.
    """

    if not user_message or not user_message.strip():
        return "Please type a message."

    # Save the user's message.
    add_message(username, "user", user_message)

    # Retrieve this user's conversation history.
    history = get_history(username)

    # Convert the history into a prompt for Gemini.
    conversation = ""

    for chat in history:
        if chat["role"] == "user":
            conversation += f"\nUser: {chat['message']}\n"
        else:
            conversation += f"\nECHO: {chat['message']}\n"

    prompt = f"""
{ECHO_PERSONALITY}

CONVERSATION HISTORY:
{conversation}

Continue the conversation naturally.
Remember the previous messages when answering follow-up questions.
"""

    # Generate ECHO's response.
    response = ask_gemini(prompt)

    # Save ECHO's response.
    add_message(username, "assistant", response)

    return response
