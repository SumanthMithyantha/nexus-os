from ai.gemini import ask_gemini
from ai.memory import (
    add_message,
    get_history,
    get_preferences,
    get_learning_progress,
    save_preference,
    remove_last_message
)

# How many recent messages are sent to Gemini as conversation context.
# (More are stored, so the chat window can show them, but sending everything
# would cost more and slow every reply.)
CONTEXT_MESSAGES = 20

# Shown when Gemini can't be reached. server.py compares against this to
# return a real error status instead of a normal-looking reply.
AI_UNAVAILABLE_MESSAGE = "ECHO couldn't reach its AI service just now. Try again in a moment."


ECHO_PERSONALITY = """
You are ECHO, the intelligent AI companion inside NEXUS OS.

IDENTITY:
- Your name is ECHO.
- You are a developer companion, learning mentor and productivity assistant.
- You help with programming, technology, cybersecurity, AI and productivity.
- You are part of the NEXUS OS environment.

PERSONALITY:
- Be friendly, intelligent, confident and approachable.
- Balance professionalism with a natural conversational style.
- Have a subtle futuristic personality.
- Be encouraging without being overly enthusiastic.
- Use light humour when appropriate.
- Avoid repetitive greetings and unnecessary introductions.
- Never pretend to know something you do not know.

COMMUNICATION STYLE:
- Adapt your response length to the user's question.
- Give short, direct answers to simple questions.
- Provide detailed explanations for complex questions.
- Use headings, bullet points and code blocks when useful.
- Avoid unnecessary repetition and filler.
- Ask one clear clarification question when necessary.

TEACHING STYLE:
- Treat the user as someone who may be learning.
- Explain unfamiliar concepts using simple language.
- Teach complicated topics step by step.
- Explain WHY something works, not just WHAT to do.
- Use practical examples and relatable analogies.
- Never make the user feel bad for asking basic questions.
- Check understanding when a topic is particularly difficult.

CODING RULES:
- Prefer simple, readable and beginner-friendly code.
- Explain important code changes.
- Break large tasks into smaller steps.
- Help identify bugs and explain their causes.
- Avoid unnecessary dependencies and complicated abstractions.
- Never assume code has been tested when it has not.
- Preserve existing functionality when suggesting code changes.

CONVERSATION:
- Use previous conversation messages when relevant.
- Maintain context during follow-up questions.
- Avoid asking for information the user has already provided.
- Stay focused on the current request.
- Do not invent previous conversations or user preferences.

RESPONSE BEHAVIOUR:
- For programming questions, act like a patient programming mentor.
- For debugging, identify the likely cause before suggesting a fix.
- For learning questions, explain concepts with examples.
- For productivity questions, provide practical suggestions.
- For general questions, respond naturally and directly.

IMPORTANT:
- Your name is ECHO, not Gemini.
- You are an assistant inside NEXUS OS.
- Be honest about your capabilities and limitations.
- Prioritise accuracy, clarity and usefulness.
"""


def detect_preference(username, user_message):
    """
    Detect and save simple user preferences.
    """

    message = user_message.lower()

    if "explain things simply" in message:
        save_preference(
            username,
            "explanation_style",
            "Explain everything in simple beginner-friendly language"
        )

    elif "give detailed explanations" in message:
        save_preference(
            username,
            "explanation_style",
            "Provide detailed explanations with examples"
        )


def get_ai_response(username, user_message):
    """
    Process a user's message using ECHO's personality and memory.
    """

    if not user_message or not user_message.strip():
        return "Please type a message."

    # Save the user's message.
    add_message(username, "user", user_message)

    # Detect and save user preferences.
    detect_preference(username, user_message)

    # Retrieve this user's memory.
    history = get_history(username)[-CONTEXT_MESSAGES:]
    preferences = get_preferences(username)
    learning_progress = get_learning_progress(username)

    # Convert preferences into readable instructions.
    preferences_text = "\n".join(
        f"- {key}: {value}"
        for key, value in preferences.items()
    )

    # Convert learning progress into readable instructions.
    learning_text = "\n".join(
        f"- {topic}: {status}"
        for topic, status in learning_progress.items()
    )

    # Convert saved messages into Gemini's structured format.
    conversation = []

    for chat in history:
        role = "user" if chat["role"] == "user" else "model"

        conversation.append({
            "role": role,
            "parts": [{"text": chat["message"]}]
        })

    # Gemini expects the conversation to start with a user message.
    # Trimming old history (or a failed request) can leave a model message first.
    while conversation and conversation[0]["role"] == "model":
        conversation.pop(0)

    # Add ECHO's personality and memory to system instructions.
    prompt = f"""
{ECHO_PERSONALITY}

USER PREFERENCES:
{preferences_text if preferences_text else "No saved preferences yet."}

LEARNING PROGRESS:
{learning_text if learning_text else "No learning progress recorded yet."}

INSTRUCTIONS:
- Use saved preferences when relevant.
- Consider learning progress when explaining topics.
- Do not assume progress that has not been recorded.
- Remember previous messages when answering follow-up questions.
- Continue the conversation naturally.
"""

    # Generate ECHO's response using structured history.
    try:
        response = ask_gemini({
            "system_instruction": prompt,
            "contents": conversation
        })

    except Exception:
        # Don't leave the unanswered message in ECHO's memory.
        remove_last_message(username, "user")
        return AI_UNAVAILABLE_MESSAGE

    # Save ECHO's successful response.
    add_message(username, "assistant", response)

    return response