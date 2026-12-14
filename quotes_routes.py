"""
Daily quote route for NEXUS OS (Phase 7.4).
Login is required, the same rule as the other /api routes.
"""

from functools import wraps

from flask import Blueprint, jsonify, session

import quotes_service as quotes

quotes_bp = Blueprint("quotes", __name__)


def login_required_api(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if "user" not in session:
            return jsonify({"error": "Unauthorized"}), 401
        return view(*args, **kwargs)
    return wrapper


@quotes_bp.route("/api/quote")
@login_required_api
def get_quote():
    return jsonify(quotes.get_quote())