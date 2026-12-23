"""Phase 12.5: password reset by email."""
import hashlib
import os

from flask import Blueprint, current_app, jsonify, render_template, request
from itsdangerous import BadData, URLSafeTimedSerializer
from werkzeug.security import generate_password_hash

import rate_limit
from db import get_db
from mailer import send_email

password_bp = Blueprint("password", __name__)

LINK_MAX_AGE = 1800  # seconds
MIN_PASSWORD = 6
MAX_PASSWORD = 128


def _serializer():
    return URLSafeTimedSerializer(current_app.secret_key, salt="reset-password")


def _fingerprint(user):
    """Changes when the password changes, so an old link stops working."""
    return hashlib.sha256(user.get("password", "").encode()).hexdigest()[:16]


def _field(name):
    data = request.get_json(silent=True)
    value = data.get(name) if isinstance(data, dict) else None
    return value if isinstance(value, str) else ""


def _lookup_reset_user(token):
    if not isinstance(token, str) or not token:
        return None
    try:
        data = _serializer().loads(token, max_age=LINK_MAX_AGE)
    except BadData:
        return None
    if not isinstance(data, dict):
        return None

    user = get_db()["users"].find_one({"username": data.get("username")})
    if not user or _fingerprint(user) != data.get("key"):
        return None
    return user


@password_bp.route("/forgot-password", methods=["GET"])
def forgot_password_page():
    return render_template("forgot_password.html")


@password_bp.route("/reset-password/<token>", methods=["GET"])
def reset_password_page(token):
    invalid = _lookup_reset_user(token) is None
    return render_template("reset_password.html", token=token, invalid=invalid), (400 if invalid else 200)


@password_bp.route("/api/password/forgot", methods=["POST"])
def forgot_password():
    if not rate_limit.allow(f"forgot:{request.remote_addr}", 5, 900):
        return jsonify({"error": "Too many requests. Try again in 15 minutes."}), 429

    email = _field("email").strip().lower()
    user = get_db()["users"].find_one({"email": email, "email_verified": True}) if email else None

    if user:
        token = _serializer().dumps({"username": user["username"], "key": _fingerprint(user)})
        base_url = os.getenv("APP_URL", "http://127.0.0.1:5000").rstrip("/")
        try:
            send_email(
                email,
                "Reset your NEXUS OS password",
                f"Username: {user['username']}\n\n"
                f"Open this link within 30 minutes:\n\n{base_url}/reset-password/{token}",
            )
        except Exception:
            current_app.logger.exception("Password reset email failed")

    # Same answer either way, so nobody can find out which emails have accounts.
    return jsonify({"message": "If that email is verified, a reset link has been sent."})


@password_bp.route("/api/password/reset", methods=["POST"])
def reset_password():
    if not rate_limit.allow(f"reset:{request.remote_addr}", 10, 900):
        return jsonify({"error": "Too many requests. Try again in 15 minutes."}), 429

    user = _lookup_reset_user(_field("token"))
    if not user:
        return jsonify({"error": "This link is invalid or has expired."}), 400

    password = _field("password")
    if not MIN_PASSWORD <= len(password) <= MAX_PASSWORD:
        message = f"Password must be {MIN_PASSWORD} to {MAX_PASSWORD} characters."
        return jsonify({"error": message}), 400

    get_db()["users"].update_one(
        {"username": user["username"]},
        {"$set": {"password": generate_password_hash(password)}, "$inc": {"session_version": 1}},
    )
    return jsonify({"message": "Password changed. You can sign in now."})