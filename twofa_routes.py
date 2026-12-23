"""Phase 12.6: Two-Factor Authentication (TOTP)."""
import hashlib
import hmac
import re
import secrets
import time

import pyotp
import segno
from flask import Blueprint, jsonify, redirect, render_template, request, session
from werkzeug.security import check_password_hash

import rate_limit
from db import get_db

twofa_bp = Blueprint("twofa", __name__)

CODE_RE = re.compile(r"^\d{6}$")
PENDING_MAX_AGE = 300  # 5 minutes to finish 2FA after password login


def _clean_code(value):
    if not isinstance(value, str):
        return ""
    return re.sub(r"[\s-]", "", value)


def _hash_recovery(code):
    return hashlib.sha256(code.lower().encode()).hexdigest()


def _use_recovery_code(username, code):
    """Consume a recovery code. Each one works only once."""
    hashed = _hash_recovery(code)
    result = get_db()["users"].update_one(
        {"username": username, "totp_recovery": hashed},
        {"$pull": {"totp_recovery": hashed}},
    )
    return bool(result.matched_count)


def _json_field(name):
    data = request.get_json(silent=True)
    value = data.get(name) if isinstance(data, dict) else None
    return value if isinstance(value, str) else ""


def _verify_totp(secret, code, last_counter=None):
    """Return the matched 30s time step on success, or None."""
    if not secret or not CODE_RE.match(code):
        return None
    totp = pyotp.TOTP(secret)
    current_step = int(time.time() // totp.interval)
    for offset in (0, -1, 1):
        step = current_step + offset
        if last_counter is not None and step <= last_counter:
            continue
        if hmac.compare_digest(totp.generate_otp(step), code):
            return step
    return None


def _pending_username():
    username = session.get("pending_2fa_user")
    started = session.get("pending_2fa_at")
    if not username or not isinstance(started, int):
        return None
    if time.time() - started > PENDING_MAX_AGE:
        session.pop("pending_2fa_user", None)
        session.pop("pending_2fa_at", None)
        return None
    return username


@twofa_bp.route("/2fa", methods=["GET"])
def twofa_page():
    if "user" in session:
        return redirect("/")
    if not _pending_username():
        return redirect("/login")
    return render_template("twofa.html")


@twofa_bp.route("/2fa", methods=["POST"])
def twofa_verify_login():
    if "user" in session:
        return redirect("/")
    username = _pending_username()
    if not username:
        return redirect("/login")

    ip_key = f"2fa:{request.remote_addr}"
    user_key = f"2fa-user:{username}"
    if not rate_limit.allow(ip_key, 5, 300) or not rate_limit.allow(user_key, 5, 300):
        return render_template(
            "twofa.html",
            error="Too many attempts. Wait 5 minutes and try again.",
        ), 429

    code = _clean_code(request.form.get("code") or "")
    users = get_db()["users"]
    user = users.find_one({"username": username})
    if not user or not user.get("totp_enabled") or not user.get("totp_secret"):
        session.clear()
        return redirect("/login")

    step = _verify_totp(user["totp_secret"], code, user.get("totp_last_counter"))
    if step is None:
        if not _use_recovery_code(username, code):
            return render_template("twofa.html", error="Invalid or expired code."), 401
        rate_limit.refund(ip_key)
        rate_limit.refund(user_key)
        version = session.get("sv", 0)
        session.clear()
        session["sv"] = version
        session["user"] = username
        session.permanent = True
        return redirect("/")

    # Atomically consume this time step so the same code can't be replayed.
    claimed = users.update_one(
        {
            "username": username,
            "$or": [
                {"totp_last_counter": {"$lt": step}},
                {"totp_last_counter": {"$exists": False}},
            ],
        },
        {"$set": {"totp_last_counter": step}},
    )
    if not claimed.matched_count:
        return render_template("twofa.html", error="Invalid or expired code."), 401

    rate_limit.refund(ip_key)
    rate_limit.refund(user_key)
    version = session.get("sv", 0)
    session.clear()
    session["sv"] = version
    session["user"] = username
    session.permanent = True
    return redirect("/")


@twofa_bp.route("/api/2fa/status", methods=["GET"])
def twofa_status():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    user = get_db()["users"].find_one({"username": session["user"]}) or {}
    return jsonify({"enabled": bool(user.get("totp_enabled"))})


@twofa_bp.route("/api/2fa/setup", methods=["POST"])
def twofa_setup():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    username = session["user"]
    if not rate_limit.allow(f"2fa-setup:{username}", 5, 600):
        return jsonify({"error": "Too many requests. Try again in 10 minutes."}), 429

    users = get_db()["users"]
    user = users.find_one({"username": username})
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    if user.get("totp_enabled"):
        return jsonify({"error": "Two-factor authentication is already enabled."}), 409

    secret = pyotp.random_base32()
    users.update_one({"username": username}, {"$set": {"totp_pending_secret": secret}})
    uri = pyotp.TOTP(secret).provisioning_uri(name=username, issuer_name="NEXUS OS")
    qr = segno.make(uri).svg_data_uri(scale=5, border=2)
    return jsonify({"secret": secret, "qr": qr})


@twofa_bp.route("/api/2fa/enable", methods=["POST"])
def twofa_enable():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    username = session["user"]
    if not rate_limit.allow(f"2fa-enable:{username}", 5, 300):
        return jsonify({"error": "Too many attempts. Wait 5 minutes and try again."}), 429

    users = get_db()["users"]
    user = users.find_one({"username": username})
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    if user.get("totp_enabled"):
        return jsonify({"error": "Two-factor authentication is already enabled."}), 409

    pending = user.get("totp_pending_secret")
    if not pending:
        return jsonify({"error": "Start 2FA setup first."}), 400

    step = _verify_totp(pending, _clean_code(_json_field("code")))
    if step is None:
        return jsonify({"error": "Invalid code. Check your authenticator app and try again."}), 400

    codes = [f"{c[:5]}-{c[5:]}" for c in (secrets.token_hex(5) for _ in range(8))]
    users.update_one(
        {"username": username},
        {
            "$set": {
                "totp_recovery": [_hash_recovery(c.replace("-", "")) for c in codes],
                "totp_enabled": True,
                "totp_secret": pending,
                "totp_last_counter": step,
            },
            "$unset": {"totp_pending_secret": ""},
        },
    )
    return jsonify({
        "enabled": True,
        "message": "Two-factor authentication enabled.",
        "recovery_codes": codes,
    })


@twofa_bp.route("/api/2fa/disable", methods=["POST"])
def twofa_disable():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    username = session["user"]
    if not rate_limit.allow(f"2fa-disable:{username}", 5, 300):
        return jsonify({"error": "Too many attempts. Wait 5 minutes and try again."}), 429

    users = get_db()["users"]
    user = users.find_one({"username": username})
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    if not user.get("totp_enabled") or not user.get("totp_secret"):
        return jsonify({"error": "Two-factor authentication is not enabled."}), 400

    password = _json_field("password")
    try:
        pw_ok = bool(user.get("password")) and check_password_hash(user["password"], password)
    except ValueError:
        pw_ok = False
    if not pw_ok:
        return jsonify({"error": "Incorrect password."}), 400

    code = _clean_code(_json_field("code"))
    if (_verify_totp(user["totp_secret"], code, user.get("totp_last_counter")) is None
            and not _use_recovery_code(username, code)):
        return jsonify({"error": "Invalid or expired 2FA code."}), 400

    users.update_one(
        {"username": username},
        {
            "$set": {"totp_enabled": False},
            "$unset": {
                "totp_secret": "",
                "totp_pending_secret": "",
                "totp_last_counter": "",
                "totp_recovery": "",
            },
        },
    )
    return jsonify({"enabled": False, "message": "Two-factor authentication disabled."})