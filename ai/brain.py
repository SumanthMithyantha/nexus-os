from ai.gemini import ask_gemini
from ai.memory import (
    add_message,
    get_history,
    get_preferences,
    get_learning_progress,
    save_preference,
    remove_last_message,
    get_study_plans,
    save_study_plan,
    complete_study_day,
    complete_study_topic,
)

from ai.router import route_command


# How many recent messages are sent to Gemini as conversation context.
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

CAPABILITIES = """
WHAT YOU CAN DO IN NEXUS OS:
- Chat, explain, debug, refactor and generate code.
- Read files from the user's uploads folder when they mention a filename.
- Dashboard commands run automatically when the user types them exactly like:
  "add task: <title>", "done: <title>", "show today's goals".
- You cannot change the dashboard any other way. Never claim you added,
  changed or saved something unless a command handled it. If the user asks
  for a dashboard action, tell them the exact command to type.
"""

MODES = {
    "debug": "MODE: Debugging. Identify the likely root cause first, show the fixed code, then explain the fix briefly.",
    "explain": "MODE: Explaining. Use simple language, one small practical example, and explain WHY it works.",
    "create": "MODE: Creating code. Give complete, working code in one code block, then a one-line note on how to use it.",
    "summary": "MODE: Summarizing. Give key points and any action items, nothing more.",
    "study": """
MODE: Study planning.

Help the user create a realistic and manageable study plan.

RULES:
- Ask for the subject or topics if missing.
- Ask for the available study time and deadline if missing.
- Divide large topics into smaller study sessions.
- Include short breaks.
- Prioritize difficult and important topics.
- Avoid unrealistic schedules.

FORMAT:
1. Study goal
2. Daily schedule with time blocks
3. Topics to cover
4. Revision time
5. Practice questions or tasks
6. Progress checkpoint
""",
}


def detect_mode(message):
    """Pick a task mode from simple keywords (returns None if nothing fits)."""
    low = message.lower()
    if any(k in low for k in ("debug", "traceback", "error", "not working", "bug")):
        return "debug"
    if "study plan" in low or "plan my study" in low or low.startswith("/study"):
        return "study"
    if "summarize" in low or "summary" in low:
        return "summary"
    if low.startswith(("create", "generate", "write", "make")):
        return "create"
    if low.startswith(("explain", "what is", "what are", "how does", "how do")):
        return "explain"
    return None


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


# User-chosen response style (Settings > ECHO AI). Keys match server.py's settings schema.
TONES = {
    "friendly": "TONE: Warm, encouraging and conversational. A little light humour is fine.",
    "professional": "TONE: Polished and professional. Neutral and precise, with no jokes or slang.",
    "concise": "TONE: Brief and to the point. No small talk and no filler.",
}

LENGTHS = {
    "short": "LENGTH: Keep answers short, usually one to four sentences or a few bullets. Expand only if the user asks for more or the task needs code.",
    "balanced": "LENGTH: Match the length to the question: brief for simple questions, fuller for complex ones.",
    "detailed": "LENGTH: Give thorough answers with explanations, examples and edge cases.",
}


def style_instructions(style):
    """Turn the user's saved tone and length choices into prompt text (safe defaults)."""
    style = style or {}
    tone = TONES.get(style.get("tone"), TONES["friendly"])
    length = LENGTHS.get(style.get("response_length"), LENGTHS["balanced"])
    return (
        "RESPONSE STYLE (chosen by the user in Settings, so follow it):\n"
        f"- {tone}\n"
        f"- {length}\n"
        "- If the user's message asks for a different length or tone, follow the message."
    )

def get_ai_response(username, user_message, task_actions=None, style=None):
    """
    Process a user's message using ECHO's personality and memory.
    """

    if not user_message or not user_message.strip():
        return "Please type a message."

    # 1. Dashboard commands are handled directly, without calling Gemini.
    command_reply = route_command(username, user_message, task_actions)
    if command_reply is not None:
        add_message(username, "user", user_message)
        add_message(username, "assistant", command_reply)
        return command_reply

    # Save the user's message.
    add_message(username, "user", user_message)

    # Detect and save user preferences.
    detect_preference(username, user_message)

    # Retrieve this user's memory.
    history = get_history(username)[-CONTEXT_MESSAGES:]
    preferences = get_preferences(username)
    learning_progress = get_learning_progress(username)
    study_plans = get_study_plans(username)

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

    # Convert saved study plans into readable instructions.
    study_plan_lines = []

    for index, plan in enumerate(study_plans, start=1):

        if isinstance(plan, dict):
            plan_text = plan.get("plan", "")
            completed_days = plan.get("completed_days", [])
            completed_topics = plan.get("completed_topics", [])

            study_plan_lines.append(
                f"Plan {index}: {plan_text}\n"
                f"Completed days: {completed_days}\n"
                f"Completed topics: {completed_topics}"
            )

        else:
            study_plan_lines.append(
                f"Plan {index}: {plan}"
            )

    study_plans_text = "\n\n".join(study_plan_lines)

    # Convert saved messages into Gemini's structured format.
    conversation = []

    for chat in history:
        role = "user" if chat["role"] == "user" else "model"

        conversation.append({
            "role": role,
            "parts": [{"text": chat["message"]}]
        })

    # Gemini expects the conversation to start with a user message.
    while conversation and conversation[0]["role"] == "model":
        conversation.pop(0)

    # Pick a task mode, if the message fits one.
    mode = detect_mode(user_message)
    mode_text = MODES[mode] if mode else ""
    style_text = style_instructions(style)

    # Add ECHO's personality and memory to system instructions.
    prompt = f"""
{ECHO_PERSONALITY}

{CAPABILITIES}

USER PREFERENCES:
{preferences_text if preferences_text else "No saved preferences yet."}

LEARNING PROGRESS:
{learning_text if learning_text else "No learning progress recorded yet."}

SAVED STUDY PLANS:
{study_plans_text if study_plans_text else "No saved study plans yet."}

{mode_text}

{style_text}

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

    # Save newly generated study plans.
    if mode == "study":
        save_study_plan(username, response)

    return response