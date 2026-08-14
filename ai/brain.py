from ai.gemini import ask_gemini


def get_ai_response(user_message):
    """
    Process the user's message and return ECHO's response.
    """

    if not user_message:
        return "Please type a message."

    response = ask_gemini(user_message)

    return response