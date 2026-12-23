"""Phase 12.4: optional email address with a verification link."""
import os
import re

from flask import Blueprint, current_app, jsonify, request, session
from itsdangerous import BadData, URLSafeTimedSerializer
from werkzeug.security import check_password_hash

import rate_limit
from db import get_db
from mailer import send_email

email_bp = Blueprint("email", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
LINK_MAX_AGE = 3600  # seconds


def _serializer():
    return URLSafeTimedSerializer(current_app.secret_key, salt="verify-email")


def _used_by_someone_else(email, username):
    query = {"email": email, "email_verified": True, "username": {"$ne": username}}
    return get_db()["users"].find_one(query) is not None


@email_bp.route("/api/email", methods=["GET"])
def get_email():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    user = get_db()["users"].find_one({"username": session["user"]}) or {}
    return jsonify({"email": user.get("email", ""), "verified": user.get("email_verified", False)})


@email_bp.route("/api/email", methods=["POST"])
def set_email():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    username = session["user"]

    data = request.get_json(silent=True)
    email = data.get("email") if isinstance(data, dict) else None
    email = email.strip().lower() if isinstance(email, str) else ""
    if len(email) > 254 or not EMAIL_RE.match(email):
        return jsonify({"error": "Enter a valid email address."}), 400

    if not rate_limit.allow(f"email:{username}", 3, 600):
        return jsonify({"error": "Too many emails. Try again in 10 minutes."}), 429
    password = data.get("password")
    user = get_db()["users"].find_one({"username": username}) or {}
    if not isinstance(password, str) or not user.get("password") \
            or not check_password_hash(user["password"], password):
        return jsonify({"error": "Incorrect password."}), 400

    if _used_by_someone_else(email, username):
        return jsonify({"error": "That email is already in use."}), 409

    get_db()["users"].update_one(
        {"username": username}, {"$set": {"email": email, "email_verified": False}}
    )

    token = _serializer().dumps({"username": username, "email": email})
    base_url = os.getenv("APP_URL", "http://127.0.0.1:5000").rstrip("/")
    try:
        send_email(
            email,
            "Verify your NEXUS OS email",
            f"Open this link within 1 hour:\n\n{base_url}/verify-email/{token}",
        )
    except Exception:
        current_app.logger.exception("Verification email failed")
        return jsonify({"error": "Could not send the email. Try again later."}), 502

    return jsonify({"message": "Verification email sent."})


@email_bp.route("/verify-email/<token>")
def verify_email(token):
    invalid = ("This link is invalid or has expired.", 400)
    try:
        data = _serializer().loads(token, max_age=LINK_MAX_AGE)
    except BadData:
        return invalid

    if _used_by_someone_else(data["email"], data["username"]):
        return invalid

    result = get_db()["users"].update_one(
        {"username": data["username"], "email": data["email"]},
        {"$set": {"email_verified": True}},
    )
    if not result.matched_count:
        return invalid
    return 'Email verified. <a href="/">Back to NEXUS OS</a>'