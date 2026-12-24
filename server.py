"""
NEXUS OS Flask backend.

Run:   py server.py
Dev:   set FLASK_DEBUG=1 for auto-reload (local use only - never expose debug mode).
"""

import json
import os
import re
import secrets
import tempfile
import threading
from datetime import date, datetime, timedelta
from functools import wraps
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, render_template, request, session
from markupsafe import escape
from werkzeug.security import check_password_hash, generate_password_hash
from urllib.parse import urlsplit
import rate_limit
import tempfile
import threading
import time
from werkzeug.middleware.proxy_fix import ProxyFix
import logging



BASE_DIR = Path(__file__).resolve().parent

# Load .env FIRST. The ai.* modules read GEMINI_MODEL when they are imported,
# so the environment must be ready before the imports below.
load_dotenv(BASE_DIR / ".env")
from db import get_db
from ai.brain import AI_UNAVAILABLE_MESSAGE, get_ai_response  # noqa: E402
from ai.features import MAX_INPUT_CHARS, run_feature  # noqa: E402
from ai.memory import (  # noqa: E402
    clear_history,
    set_history,
    get_preferences,
    get_learning_progress,
    get_study_plans,
    get_history,
    complete_study_day,
    complete_study_topic,
    get_latest_study_progress,
)
from ai.prompts import PROMPTS  # noqa: E402

# Phase 8: file reading (text files now, PDFs next).
from file_service import FileReadError, read_upload  # noqa: E402

# Phase 6: analytics blueprint and storage (XP log, coding sessions, goals).
from analytics import analytics_bp  # noqa: E402
import analytics_store as store  # noqa: E402

# Phase 7: live GitHub data.
from github_routes import github_bp  # noqa: E402
# Phase 7.2: live weather.
from weather_routes import weather_bp  # noqa: E402

# Phase 7.3: live news.
from news_routes import news_bp  # noqa: E402

# Phase 7.4: daily quote.
from quotes_routes import quotes_bp  # noqa: E402

from email_routes import email_bp  # noqa: E402

from password_routes import password_bp  # noqa: E402

from twofa_routes import twofa_bp  # noqa: E402

from pymongo import ReplaceOne

# =========================
# CONFIG
# =========================

def _load_secret_key():
    """SECRET_KEY from the environment, else a random key saved to .secret_key."""
    key = os.environ.get("SECRET_KEY")
    if key:
        return key

    key_file = BASE_DIR / ".secret_key"
    try:
        key = key_file.read_text(encoding="utf-8").strip()
        if key:
            return key
    except FileNotFoundError:
        pass

    key = secrets.token_hex(32)
    key_file.write_text(key, encoding="utf-8")
    return key


IS_PRODUCTION = os.environ.get("RENDER") == "true"  # Render sets this

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

if IS_PRODUCTION and not os.environ.get("SECRET_KEY"):
    raise RuntimeError("SECRET_KEY must be set in production")

app = Flask(__name__)
app.secret_key = _load_secret_key()
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=IS_PRODUCTION,  # HTTPS-only cookie online
    PERMANENT_SESSION_LIFETIME=timedelta(days=14),
    MAX_CONTENT_LENGTH=2 * 1024 * 1024,  # reject oversized requests (2 MB)
)

if IS_PRODUCTION:
    # Trust Render's proxy for the visitor's IP, HTTPS and host name
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

app.register_blueprint(analytics_bp)
app.register_blueprint(github_bp)
app.register_blueprint(weather_bp)
app.register_blueprint(news_bp)
app.register_blueprint(quotes_bp)
app.register_blueprint(email_bp)
app.register_blueprint(password_bp)
app.register_blueprint(twofa_bp)

@app.before_request
def block_cross_site_requests():
    """CSRF protection: only our own pages may send data-changing requests."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return None

    site = request.headers.get("Sec-Fetch-Site")
    if site is not None:
        allowed = site in ("same-origin", "none")
    else:
        origin = request.headers.get("Origin")
        allowed = origin is None or urlsplit(origin).netloc == request.host

    if not allowed:
        return jsonify({"message": "Cross-site request blocked."}), 403
    return None

@app.before_request
def end_old_sessions():
    """Sign out sessions that started before the last password reset."""
    if request.endpoint == "static" or "user" not in session:
        return None
    user = get_db()["users"].find_one({"username": session["user"]})
    if user and session.get("sv", 0) != user.get("session_version", 0):
        session.clear()
    return None

XP_PER_LEVEL = 100
TASK_XP = 20
GOALS_XP = 20
DAILY_XP = 25
HABIT_XP = 50

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,24}$")
MIN_PASSWORD = 6
MAX_PASSWORD = 128
MAX_TASK_LENGTH = 200
MAX_CHAT_LENGTH = 2000
MAX_TOPIC_LENGTH = 100
MAX_LABEL_LENGTH = 200

# Files ECHO can explain as code (PDFs and plain notes can only be summarized).
CODE_EXTENSIONS = {".py", ".js", ".html", ".css", ".json"}

# Control characters except tab, newline and carriage return (code needs those).
CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

ACHIEVEMENTS = [
    ("🏆 Reached Level 2", lambda u: u["level"] >= 2),
    ("⭐ Reached Level 5", lambda u: u["level"] >= 5),
    ("🚀 XP Master", lambda u: u["xp"] >= 200),
]


# =========================
# JSON STORAGE
# =========================

class DataFileError(RuntimeError):
    """A data file is missing or isn't valid JSON."""


_lock = threading.RLock()


def read_json(filename, default=None):
    path = BASE_DIR / filename
    try:
        with open(path, "r", encoding="utf-8") as file:
            return json.load(file)
    except FileNotFoundError:
        if default is not None:
            return default
        raise DataFileError(f"{filename} is missing.")
    except json.JSONDecodeError as error:
        raise DataFileError(
            f"{filename} is not valid JSON ({error}). If it contains lines starting "
            "with <<<<<<<, ======= or >>>>>>>, a git merge conflict was never resolved: "
            "remove those lines (or run fix_users_json.py for users.json)."
        )


def write_json(filename, data):
    """Write atomically so a crash mid-write can't leave a half-written file."""
    path = BASE_DIR / filename
    fd, tmp_path = tempfile.mkstemp(dir=BASE_DIR, prefix=f".{filename}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=4, ensure_ascii=False)
        os.replace(tmp_path, path)
    except BaseException:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise


def load_users():
    return list(get_db()["users"].find({}, {"_id": 0}))


def save_users(users):
    col = get_db()["users"]
    names = [u["username"] for u in users]
    col.delete_many({"username": {"$nin": names}})
    if users:
        col.bulk_write(
            [ReplaceOne({"username": u["username"]}, u, upsert=True) for u in users]
        )

def load_tasks():
    return list(get_db()["tasks"].find({}, {"_id": 0}).sort("_id", 1))


def save_tasks(tasks):
    col = get_db()["tasks"]
    col.delete_many({})
    if tasks:
        col.insert_many([dict(t) for t in tasks])


# =========================
# USER / XP HELPERS
# =========================

def level_for(xp):
    return xp // XP_PER_LEVEL + 1


def find_user(users, username):
    for user in users:
        if user.get("username") == username:
            return user
    return None


def normalize_user(user):
    """Fill in missing fields and drop old permanent reward flags (in memory)."""
    user.setdefault("xp", 0)
    user.setdefault("achievements", [])
    user["level"] = level_for(user["xp"])

    # Older versions stored rewards as permanent true/false flags. Rewards are
    # now daily, so those flags are dropped and become claimable again today.
    for legacy in ("daily_reward", "habit_reward", "goals_reward"):
        if isinstance(user.get(legacy), bool):
            del user[legacy]
    return user


def award_xp(user, amount):
    user["xp"] += amount
    user["level"] = level_for(user["xp"])
    for label, unlocked in ACHIEVEMENTS:
        if unlocked(user) and label not in user["achievements"]:
            user["achievements"].append(label)


def user_state(user):
    today = date.today().isoformat()
    return {
        "xp": user["xp"],
        "level": user["level"],
        "achievements": user["achievements"],
        "rewards": {
            "daily": user.get("daily_reward_date") == today,
            "habits": user.get("habit_reward_date") == today,
            "goals": user.get("goals_reward_date") == today,
        },
    }


# =========================
# AUTH HELPERS
# =========================

def api_login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if "user" not in session:
            return jsonify({"error": "Unauthorized"}), 401
        return view(*args, **kwargs)
    return wrapper

AI_LIMIT = 10          # requests
AI_LIMIT_WINDOW = 60   # seconds


def limit_ai(view):
    """One shared per-user limit for the routes that call Gemini."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not rate_limit.allow(f"ai:{session['user']}", AI_LIMIT, AI_LIMIT_WINDOW):
            message = "You're sending requests too fast. Wait a minute and try again."
            return jsonify({"error": message, "response": message}), 429
        return view(*args, **kwargs)
    return wrapper
# =========================
# INPUT VALIDATION (ECHO)
# =========================

def respect_chat_privacy(view):
    """If the user turned off "Save chat history", put their saved chat back as it was after the request."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        username = session["user"]
        user = find_user(load_users(), username)
        keep = user is None or user_settings(user)["privacy"]["save_chat_history"]
        before = None if keep else list(get_history(username))
        try:
            return view(*args, **kwargs)
        finally:
            if before is not None:
                set_history(username, before)
    return wrapper

def json_body():
    """The request's JSON as a dict. Anything else (list, string, bad JSON) becomes {}."""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def clean_text(value, max_length, label="Message"):
    """
    Validate user text. Returns (text, None) on success or (None, error_message).

    - must be a string (numbers, lists and objects are rejected, not converted)
    - control characters are removed
    - must not be empty, and must not exceed max_length (rejected, not cut off)
    """
    if not isinstance(value, str):
        return None, f"{label} must be text."

    text = CONTROL_CHARS_RE.sub("", value).strip()

    if not text:
        return None, f"{label} cannot be empty."
    if len(text) > max_length:
        return None, f"{label} is too long (max {max_length} characters)."

    return text, None


# =========================
# ERROR HANDLERS
# =========================

@app.errorhandler(DataFileError)
def handle_data_error(error):
    app.logger.error(error)
    if request.path.startswith("/api/"):
        return jsonify({"error": str(error)}), 500
    return (
        "<h1>A data file needs fixing</h1>"
        f"<p>{escape(str(error))}</p>"
    ), 500


@app.errorhandler(404)
def handle_not_found(error):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Not found"}), 404
    return error


@app.errorhandler(413)
def handle_too_large(error):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Request is too large."}), 413
    return error


# =========================
# PAGES
# =========================

@app.route("/")
def home():
    if "user" not in session:
        return redirect("/login")
    return render_template("index.html", **page_context(session["user"]))


@app.route("/settings")
def settings_page():
    if "user" not in session:
        return redirect("/login")
    return render_template("settings.html", **page_context(session["user"]))
    



@app.route("/login", methods=["GET"])
def login_page():
    if "user" in session:
        return redirect("/")
    notice = "Account created. Sign in to continue." if request.args.get("registered") else None
    return render_template("login.html", notice=notice)


@app.route("/login", methods=["POST"])
def login():
    username = (request.form.get("username") or "").strip()
    password = request.form.get("password") or ""

    limit_key = f"login:{request.remote_addr}"
    if not rate_limit.allow(limit_key, 5, 300):
        return render_template(
            "login.html",
            error="Too many attempts. Wait 5 minutes and try again.",
            form_username=username,
        ), 429

    user = find_user(load_users(), username)
    valid = False
    if user and user.get("password"):
        try:
            valid = check_password_hash(user["password"], password)
        except ValueError:
            valid = False

    if not valid:
        return render_template(
            "login.html",
            error="Incorrect username or password.",
            form_username=username,
        ), 401

    rate_limit.refund(limit_key)
    session.clear()
    session["sv"] = user.get("session_version", 0)
    if user.get("totp_enabled") and user.get("totp_secret"):
        session["pending_2fa_user"] = user["username"]
        session["pending_2fa_at"] = int(time.time())
        return redirect("/2fa")

    session["user"] = user["username"]
    session.permanent = True
    return redirect("/")

@app.route("/signup", methods=["GET"])
def signup_page():
    if "user" in session:
        return redirect("/")
    return render_template("signup.html")


@app.route("/signup", methods=["POST"])
def signup():
    username = (request.form.get("username") or "").strip()
    password = request.form.get("password") or ""

    def fail(message, status=400):
        return render_template("signup.html", error=message, form_username=username), status
    if not rate_limit.allow(f"signup:{request.remote_addr}", 10, 3600):
        return fail("Too many signup attempts. Try again later.", 429)
    if not USERNAME_RE.match(username):
        return fail("Username must be 3–24 characters: letters, numbers, dots, dashes or underscores.")
    if len(password) < MIN_PASSWORD:
        return fail(f"Password must be at least {MIN_PASSWORD} characters.")
    if len(password) > MAX_PASSWORD:
        return fail(f"Password must be {MAX_PASSWORD} characters or fewer.")

    with _lock:
        users = load_users()
        if any(u.get("username", "").lower() == username.lower() for u in users):
            return fail("That username is taken. Try another.", 409)

        users.append({
            "username": username,
            "password": generate_password_hash(password),
            "xp": 0,
            "level": 1,
            "achievements": [],
        })
        save_users(users)

    return redirect("/login?registered=1")


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# =========================
# ECHO AI
# =========================

@app.route("/api/chat", methods=["POST"])
@api_login_required
@limit_ai
@respect_chat_privacy
def ai_chat():
    data = json_body()
    message, error = clean_text(data.get("message"), MAX_CHAT_LENGTH, "Message")
    if error:
        # "response" is included too, so a frontend that only reads
        # data.response still shows the problem to the user.
        return jsonify({"error": error, "response": error}), 400

    user = find_user(load_users(), session["user"])
    style = user_settings(user)["ai"] if user else None

    response = get_ai_response(
        session["user"],
        message,
        task_actions=TASK_ACTIONS,
        style=style,
    )

    if response == AI_UNAVAILABLE_MESSAGE:
        return jsonify({"error": response, "response": response}), 503

    return jsonify({"response": response})


@app.route("/api/read-file", methods=["POST"])
@api_login_required
def read_file():
    """
    Read a text file the user uploads and return its contents.

    Send multipart/form-data with the file in a field named "file".
    The file is read in memory and never saved to disk.
    Returns: {"filename": "...", "content": "...", "truncated": false}
    """
    try:
        result = read_upload(request.files.get("file"), MAX_INPUT_CHARS)
    except FileReadError as error:
        return jsonify({"error": str(error)}), 400

    return jsonify(result)


@app.route("/api/files/analyze", methods=["POST"])
@api_login_required
@limit_ai
@respect_chat_privacy
def analyze_file():
    """
    Upload a file and have ECHO summarize or explain it.

    Send multipart/form-data with:
      file   - the file (text, code or PDF)
      action - "summarize" or "explain" (explain works on code files only)
    Returns: {"filename": "...", "action": "...", "truncated": false, "response": "..."}
    """
    action = request.form.get("action", "summarize")

    if action == "summarize":
        mode, verb = "summarize_notes", "Summarize"
    elif action == "explain":
        mode, verb = "explain_code", "Explain"
    else:
        return jsonify({"error": "Action must be 'summarize' or 'explain'."}), 400

    try:
        result = read_upload(request.files.get("file"), MAX_INPUT_CHARS)
    except FileReadError as error:
        return jsonify({"error": str(error)}), 400

    if action == "explain" and Path(result["filename"]).suffix.lower() not in CODE_EXTENSIONS:
        return jsonify({"error": "Explain works on code files. Try Summarize for this file."}), 400

    user = find_user(load_users(), session["user"])
    style = user_settings(user)["ai"] if user else None

    outcome = run_feature(
        mode,
        result["content"],
        username=session["user"],
        label=f"{verb} file: {result['filename']}"[:MAX_LABEL_LENGTH],
        style=style,
    )

    if not outcome["ok"]:
        return jsonify({"error": outcome["error"]}), 400

    return jsonify({
        "filename": result["filename"],
        "action": action,
        "truncated": result["truncated"],
        "response": outcome["result"],
    })


@app.route("/api/chat/history", methods=["GET"])
@api_login_required
def get_chat_history():
    """The saved conversation, oldest first. The server's memory is the source of truth."""
    history = [
        {
            "sender": "user" if chat.get("role") == "user" else "echo",
            "message": chat.get("message", ""),
        }
        for chat in get_history(session["user"])
    ]

    response = jsonify({"history": history})
    response.headers["Cache-Control"] = "no-store"
    return response


@app.route("/api/chat/clear", methods=["POST"])
@api_login_required
def clear_ai_chat():
    username = session["user"]

    clear_history(username)

    return jsonify({
        "message": "ECHO conversation cleared successfully."
    })


@app.route("/api/ai/<mode>", methods=["POST"])
@api_login_required
@limit_ai
@respect_chat_privacy
def ai_feature(mode):
    """
    One-shot AI tools. Valid modes: explain_code, debug_code, refactor_code,
    generate_code, summarize_notes, study_help.
    Body: {"text": "...", "topic": "optional, study_help only", "label": "optional"}
    """
    if mode not in PROMPTS:
        return jsonify({"error": "Unknown mode"}), 404

    data = json_body()

    text, error = clean_text(data.get("text"), MAX_INPUT_CHARS, "Text")
    if error:
        return jsonify({"error": error}), 400

    # Topic is optional (only used by study_help to record learning progress).
    topic = data.get("topic")
    if topic in (None, ""):
        topic = None
    else:
        topic, error = clean_text(topic, MAX_TOPIC_LENGTH, "Topic")
        if error:
            return jsonify({"error": error}), 400

    # Optional short text to show in chat history instead of the full input.
    label = data.get("label")
    if label in (None, ""):
        label = None
    else:
        label, error = clean_text(label, MAX_LABEL_LENGTH, "Label")
        if error:
            return jsonify({"error": error}), 400

    user = find_user(load_users(), session["user"])
    style = user_settings(user)["ai"] if user else None

    outcome = run_feature(
        mode,
        text,
        username=session["user"],
        topic=topic,
        label=label,
        style=style,
    )

    if not outcome["ok"]:
        return jsonify({"error": outcome["error"]}), 400

    return jsonify({"response": outcome["result"]})


# =========================
# ECHO DASHBOARD ACTIONS
# (called by ai/router.py through TASK_ACTIONS below; each one
#  returns the reply text that ECHO shows in the chat)
# =========================

def echo_add_task(username, title):
    """Add a task to the user's real dashboard task list."""
    title = title.strip()

    if not title:
        return "Please provide a task title."

    if len(title) > MAX_TASK_LENGTH:
        return f"Tasks can be up to {MAX_TASK_LENGTH} characters."

    with _lock:
        tasks = load_tasks()
        tasks.append({
            "username": username,
            "text": title,
            "completed": False
        })
        save_tasks(tasks)

    return f"✅ Task added: **{title}**"


def echo_complete_task(username, title):
    """Complete a user's task and award XP using the existing system."""
    with _lock:
        tasks = load_tasks()

        task = next(
            (
                t for t in tasks
                if t.get("username") == username
                and t.get("text", "").lower() == title.lower()
                and not t.get("completed")
            ),
            None
        )

        if not task:
            return f"I couldn't find an open task called '{title}'."

        task["completed"] = True
        task["completed_at"] = datetime.now().isoformat(timespec="seconds")
        save_tasks(tasks)

        users = load_users()
        user = find_user(users, username)

        awarded = 0
        if user:
            normalize_user(user)
            award_xp(user, TASK_XP)
            save_users(users)
            store.log_xp(TASK_XP, source="task", username=username)
            awarded = TASK_XP

    # Outside the "if user" block, so this always returns a message.
    return f"🎯 Done: **{title}**. You earned {awarded} XP."


def echo_delete_task(username, title):
    """Delete a task belonging to the specified user."""
    title = title.strip()

    if not title:
        return "Please provide a task title."

    with _lock:
        tasks = load_tasks()

        task = next(
            (
                t for t in tasks
                if t.get("username") == username
                and t.get("text", "").lower() == title.lower()
            ),
            None
        )

        if not task:
            return f"I couldn't find a task called '{title}'."

        tasks.remove(task)
        save_tasks(tasks)

    return f"Task deleted: **{title}**"


def echo_show_tasks(username):
    """Show the user's existing dashboard tasks."""
    tasks = [
        task for task in load_tasks()
        if task.get("username") == username
    ]

    if not tasks:
        return "You have no tasks yet. Want to add one?"

    lines = [
        f"{'✔' if task.get('completed') else '○'} {task.get('text', '')}"
        for task in tasks
    ]

    return "📋 **Your dashboard tasks**\n" + "\n".join(lines)


def echo_show_progress(username):
    """Show the user's current XP and level progress."""
    users = load_users()
    user = find_user(users, username)

    if not user:
        return "I couldn't find your account progress."

    normalize_user(user)

    xp = user["xp"]
    level = user["level"]
    remaining = XP_PER_LEVEL - (xp % XP_PER_LEVEL)

    return (
        f"Your current progress: **Level {level}** "
        f"with **{xp} XP**. "
        f"You need {remaining} more XP to reach "
        f"Level {level + 1}."
    )


def echo_show_productivity(username):
    """Summarize the user's dashboard productivity."""
    tasks = [
        task for task in load_tasks()
        if task.get("username") == username
    ]

    total = len(tasks)
    completed = sum(1 for task in tasks if task.get("completed"))
    pending = total - completed

    user = find_user(load_users(), username)

    if not user:
        return "I couldn't find your productivity information."

    state = user_state(normalize_user(user))
    rewards = state["rewards"]

    return (
        f"**Your productivity summary**\n\n"
        f"Total tasks: {total}\n"
        f"Completed tasks: {completed}\n"
        f"Pending tasks: {pending}\n\n"
        f"Level: {state['level']}\n"
        f"XP: {state['xp']}\n\n"
        f"Daily reward: {'Claimed' if rewards['daily'] else 'Not claimed'}\n"
        f"Habit reward: {'Claimed' if rewards['habits'] else 'Not claimed'}\n"
        f"Goals reward: {'Claimed' if rewards['goals'] else 'Not claimed'}"
    )


def echo_complete_study_day(username, day):
    """Mark a day complete in the latest study plan."""
    if not complete_study_day(username, day):
        return "I couldn't find a compatible saved study plan."

    return f"Great work! Day {day} has been marked as completed."


def echo_complete_study_topic(username, topic):
    """Mark a topic complete in the latest study plan."""
    progress = get_latest_study_progress(username)
    already_done = bool(progress) and topic in progress["completed_topics"]

    if not complete_study_topic(username, topic):
        return "I couldn't find a compatible saved study plan."

    # Log only the first completion, so the learning chart doesn't double-count.
    if not already_done:
        store.log_study(topic)

    return f"Great work! '{topic}' has been marked as completed."


def echo_show_study_progress(username):
    """Show progress from the latest saved study plan."""

    progress = get_latest_study_progress(username)

    if not progress:
        return "You don't have a compatible saved study plan yet."

    days = progress["completed_days"]
    topics = progress["completed_topics"]

    completed_days = ", ".join(
        f"Day {day}" for day in days
    ) or "None"

    completed_topics = ", ".join(topics) or "None"

    return (
        "**Your study progress**\n\n"
        f"Completed days: {completed_days}\n"
        f"Completed topics: {completed_topics}"
    )


# The commands ai/router.py can run. Defined after the functions above so every
# name exists when the dictionary is built.
TASK_ACTIONS = {
    "add": echo_add_task,
    "complete": echo_complete_task,
    "show": echo_show_tasks,
    "delete": echo_delete_task,
    "progress": echo_show_progress,
    "productivity": echo_show_productivity,
    "complete_study_day": echo_complete_study_day,
    "complete_study_topic": echo_complete_study_topic,
    "study_progress": echo_show_study_progress,
}


# =========================
# TASKS
# =========================

@app.route("/api/tasks", methods=["GET"])
@api_login_required
def get_tasks():
    username = session["user"]
    return jsonify([t for t in load_tasks() if t.get("username") == username])


@app.route("/api/tasks", methods=["POST"])
@api_login_required
def add_task():
    data = json_body()
    text, error = clean_text(data.get("task"), MAX_TASK_LENGTH, "Task")

    if error:
        return jsonify({"message": error}), 400

    with _lock:
        tasks = load_tasks()
        tasks.append({"username": session["user"], "text": text, "completed": False})
        save_tasks(tasks)
    return jsonify({"message": "Task added"})

@app.route("/api/tasks/<int:index>", methods=["PUT"])
@api_login_required
def complete_task(index):
    username = session["user"]

    with _lock:
        tasks = load_tasks()
        mine = [t for t in tasks if t.get("username") == username]
        if not 0 <= index < len(mine):
            return jsonify({"message": "Invalid task"}), 404

        task = mine[index]
        if task.get("completed"):
            return jsonify({"message": "Task already completed", "awarded": 0})

        task["completed"] = True
        task["completed_at"] = datetime.now().isoformat(timespec="seconds")
        save_tasks(tasks)

        # XP is granted here, once per task, so it can't be farmed from the client.
        users = load_users()
        user = find_user(users, username)
        awarded = 0
        if user:
            normalize_user(user)
            award_xp(user, TASK_XP)
            save_users(users)
            store.log_xp(TASK_XP, source="task", username=username)
            awarded = TASK_XP

    return jsonify({"message": "Task completed", "awarded": awarded})


@app.route("/api/tasks/<int:index>", methods=["DELETE"])
@api_login_required
def delete_task(index):
    username = session["user"]

    with _lock:
        tasks = load_tasks()
        mine = [t for t in tasks if t.get("username") == username]
        if not 0 <= index < len(mine):
            return jsonify({"message": "Invalid task"}), 404

        tasks.remove(mine[index])
        save_tasks(tasks)
    return jsonify({"message": "Task deleted"})


# =========================
# XP + REWARDS
# =========================

@app.route("/api/xp", methods=["GET"])
@api_login_required
def get_xp():
    user = find_user(load_users(), session["user"])
    if user is None:
        session.clear()
        return jsonify({"error": "Unauthorized"}), 401
    return jsonify(user_state(normalize_user(user)))


def claim_reward(kind, amount, achievement=None):
    """Grant a once-per-day reward. kind is 'daily', 'habit' or 'goals'."""
    field = f"{kind}_reward_date"
    today = date.today().isoformat()

    with _lock:
        users = load_users()
        user = find_user(users, session["user"])
        if user is None:
            session.clear()
            return jsonify({"error": "Unauthorized"}), 401

        normalize_user(user)
        if user.get(field) == today:
            return jsonify({
                "already_claimed": True,
                "awarded": 0,
                "message": "Reward already claimed.",
                **user_state(user),
            })

        user[field] = today
        award_xp(user, amount)
        if achievement and achievement not in user["achievements"]:
            user["achievements"].append(achievement)
        save_users(users)
        store.log_xp(amount, source=kind, username=session["user"])

    return jsonify({
        "already_claimed": False,
        "awarded": amount,
        "message": f"+{amount} XP",
        **user_state(user),
    })


@app.route("/api/daily-reward", methods=["POST"])
@api_login_required
def daily_reward():
    return claim_reward("daily", DAILY_XP)


@app.route("/api/habit-reward", methods=["POST"])
@api_login_required
def habit_reward():
    return claim_reward("habit", HABIT_XP, achievement="🏅 Habit Master")


@app.route("/api/goals-reward", methods=["POST"])
@api_login_required
def goals_reward():
    return claim_reward("goals", GOALS_XP)


# =========================
# SETTINGS (Phase 10)
# =========================

ACCENT_COLORS = ("cyan", "purple", "green", "orange", "pink", "blue")

# One place that describes every setting: its type, limits and default.
SETTINGS_SCHEMA = {
    "profile": {
        "display_name": {"type": "text", "max": 40, "default": ""},
        "bio": {"type": "text", "max": 160, "default": ""},
    },
    "appearance": {
        "theme": {"type": "choice", "choices": ("dark", "light"), "default": "dark"},
        "accent": {"type": "choice", "choices": ACCENT_COLORS, "default": "blue"},
    },
    "notifications": {
        "task_reminders": {"type": "bool", "default": True},
        "reward_alerts": {"type": "bool", "default": True},
        "sound": {"type": "bool", "default": False},
    },
    "ai": {
        "tone": {"type": "choice", "choices": ("friendly", "professional", "concise"), "default": "friendly"},
        "response_length": {"type": "choice", "choices": ("short", "balanced", "detailed"), "default": "balanced"},
    },
    "privacy": {
        "save_chat_history": {"type": "bool", "default": True},
    },
}


def default_settings():
    return {
        section: {key: rule["default"] for key, rule in fields.items()}
        for section, fields in SETTINGS_SCHEMA.items()
    }


def validate_setting(section, key, value):
    """Check one value against the schema. Returns (clean_value, None) or (None, error)."""
    rule = SETTINGS_SCHEMA[section][key]
    kind = rule["type"]

    if kind == "bool":
        if isinstance(value, bool):
            return value, None
        return None, f"{key} must be true or false."

    if kind == "choice":
        if value in rule["choices"]:
            return value, None
        return None, f"{key} must be one of: {', '.join(rule['choices'])}."

    if kind == "text":
        if not isinstance(value, str):
            return None, f"{key} must be text."
        text = CONTROL_CHARS_RE.sub("", value).strip()
        if len(text) > rule["max"]:
            return None, f"{key} is too long (max {rule['max']} characters)."
        return text, None

    return None, f"{key} has an unknown type."


def user_settings(user):
    """The user's saved settings laid over the defaults. Bad saved values are ignored."""
    result = default_settings()
    stored = user.get("settings")
    if not isinstance(stored, dict):
        return result

    for section, fields in result.items():
        saved = stored.get(section)
        if not isinstance(saved, dict):
            continue
        for key in fields:
            if key in saved:
                value, error = validate_setting(section, key, saved[key])
                if error is None:
                    fields[key] = value
    return result


def display_name_for(username):
    """The name to show in the UI: the saved display name, else the username."""
    user = find_user(load_users(), username)
    if user is None:
        return username
    return user_settings(user)["profile"]["display_name"] or username

def page_context(username):
    """What every logged-in page needs: who the user is and how to dress the page."""
    user = find_user(load_users(), username)
    settings = user_settings(user) if user else default_settings()
    return {
        "username": username,
        "display_name": settings["profile"]["display_name"] or username,
        "theme": settings["appearance"]["theme"],
        "accent": settings["appearance"]["accent"],
        "notifications": settings["notifications"],
    }

@app.route("/api/settings", methods=["GET"])
@api_login_required
def get_settings():
    user = find_user(load_users(), session["user"])
    if user is None:
        session.clear()
        return jsonify({"error": "Unauthorized"}), 401
    return jsonify(user_settings(user))


@app.route("/api/settings", methods=["PUT"])
@api_login_required
def update_settings():
    """
    Partial update. Send only what changed, e.g.
    {"appearance": {"theme": "light"}, "profile": {"display_name": "Sumantha"}}
    """
    data = json_body()
    if not data:
        return jsonify({"error": "Send a JSON object of settings to change."}), 400

    # Validate everything first, so a bad value saves nothing.
    changes = {}
    for section, values in data.items():
        if section not in SETTINGS_SCHEMA or not isinstance(values, dict):
            return jsonify({"error": f"Unknown settings section: {section}"}), 400
        for key, value in values.items():
            if key not in SETTINGS_SCHEMA[section]:
                return jsonify({"error": f"Unknown setting: {section}.{key}"}), 400
            clean, error = validate_setting(section, key, value)
            if error:
                return jsonify({"error": error}), 400
            changes.setdefault(section, {})[key] = clean

    with _lock:
        users = load_users()
        user = find_user(users, session["user"])
        if user is None:
            session.clear()
            return jsonify({"error": "Unauthorized"}), 401

        settings = user_settings(user)
        for section, values in changes.items():
            settings[section].update(values)
        user["settings"] = settings
        save_users(users)

    return jsonify(settings)


# =========================
# READ-ONLY DASHBOARD DATA
# =========================

@app.route("/api/export", methods=["GET"])
@api_login_required
def export_my_data():
    """Everything NEXUS OS stores about the signed-in user, as a downloadable JSON file."""
    username = session["user"]
    user = find_user(load_users(), username)
    if user is None:
        session.clear()
        return jsonify({"error": "Unauthorized"}), 401

    hidden = ("password", "settings", "totp_secret", "totp_pending_secret", "totp_last_counter", "totp_recovery")
    account = {key: value for key, value in user.items() if key not in hidden}
    data = {
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "account": account,
        "settings": user_settings(user),
        "tasks": [task for task in load_tasks() if task.get("username") == username],
        "echo": {
            "history": get_history(username),
            "preferences": get_preferences(username),
            "learning_progress": get_learning_progress(username),
            "study_plans": get_study_plans(username),
        },
    }

    response = jsonify(data)
    response.headers["Content-Disposition"] = 'attachment; filename="nexus-os-data.json"'
    response.headers["Cache-Control"] = "no-store"
    return response

def _register_data_route(name):
    @api_login_required
    def view():
        doc = get_db()["content"].find_one({"_id": name})
        if doc is None:
            return jsonify({"error": f"{name} not found"}), 404
        return jsonify(doc["data"])
    app.add_url_rule(f"/api/{name}", endpoint=f"api_{name}", view_func=view)

for _name in ("developer", "roadmap", "projects", "github", "resources"):
    _register_data_route(_name)


# =========================
# RUN SERVER
# =========================

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=int(os.environ.get("PORT", 5000)),
        debug=os.environ.get("FLASK_DEBUG") == "1",
    )