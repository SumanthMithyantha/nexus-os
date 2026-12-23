"""Send email through Gmail, or print it in the terminal during local development."""
import os
import smtplib
import ssl
import sys
from email.message import EmailMessage
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")


def send_email(to, subject, body):
    # Local development: print the email instead of sending it.
    if os.getenv("MAIL_CONSOLE") == "1":
        print(f"\n--- EMAIL ---\nTo: {to}\nSubject: {subject}\n\n{body}\n-------------\n", flush=True)
        return

    username = os.getenv("MAIL_USERNAME")
    password = os.getenv("MAIL_APP_PASSWORD")
    if not username or not password:
        raise RuntimeError("MAIL_USERNAME or MAIL_APP_PASSWORD is missing in .env")

    message = EmailMessage()
    message["From"] = username
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)

    with smtplib.SMTP("smtp.gmail.com", 587, timeout=15) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        smtp.login(username, password)
        smtp.send_message(message)


if __name__ == "__main__":
    send_email(sys.argv[1], "NEXUS OS test", "Email sending works.")
    print("Sent.")