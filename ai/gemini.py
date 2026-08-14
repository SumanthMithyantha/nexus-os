import os
from dotenv import load_dotenv
from google import genai

# Load environment variables
load_dotenv()

# Get API Key
API_KEY = os.getenv("GEMINI_API_KEY")
print("API KEY:", API_KEY)
# Create Gemini client
client = genai.Client(api_key=API_KEY)


def ask_gemini(prompt):
    """
    Send a prompt to Gemini and return the AI response.
    """

    try:
        response = client.models.generate_content(
    model="gemini-2.5-flash-lite",
    contents=prompt
)

        return response.text

    except Exception as error:
        return f"Error: {error}"