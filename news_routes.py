"""
News route for NEXUS OS (Phase 7.3).
Login is required, the same rule as the other /api routes.
"""

from functools import wraps

from flask import Blueprint, jsonify, session

import news_service as news

news_bp = Blueprint("news", __name__)


def login_required_api(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if "user" not in session:
            return jsonify({"error": "Unauthorized"}), 401
        return view(*args, **kwargs)
    return wrapper


@news_bp.route("/api/news/<topic>")
@login_required_api
def get_news(topic):
    try:
        return jsonify(news.get_news(topic))
    except news.NewsError as error:
        status = 404 if str(error) == "Unknown news topic." else 502
        return jsonify({"error": str(error)}), status