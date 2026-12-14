"""
Weather route for NEXUS OS (Phase 7.2).
Login is required, the same rule as the other /api routes.
"""

from functools import wraps

from flask import Blueprint, jsonify, session

import weather_service as weather

weather_bp = Blueprint("weather", __name__)


def login_required_api(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if "user" not in session:
            return jsonify({"error": "Unauthorized"}), 401
        return view(*args, **kwargs)
    return wrapper


@weather_bp.route("/api/weather")
@login_required_api
def get_weather():
    try:
        return jsonify(weather.get_weather())
    except weather.WeatherError as error:
        return jsonify({"error": str(error)}), 502