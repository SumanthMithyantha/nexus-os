"""
GitHub routes for NEXUS OS (Phase 7.1).
Login is required, the same rule as the other /api routes.
"""

from functools import wraps

from flask import Blueprint, jsonify, session

import github_service as github

github_bp = Blueprint("github", __name__)


def login_required_api(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if "user" not in session:
            return jsonify({"error": "Unauthorized"}), 401
        return view(*args, **kwargs)
    return wrapper


@github_bp.route("/api/github/profile")
@login_required_api
def github_profile():
    try:
        return jsonify(github.get_profile())
    except github.GitHubError as error:
        return jsonify({"error": str(error)}), 502


@github_bp.route("/api/github/repos")
@login_required_api
def github_repos():
    try:
        return jsonify(github.get_repositories())
    except github.GitHubError as error:
        return jsonify({"error": str(error)}), 502


@github_bp.route("/api/github/activity")
@login_required_api
def github_activity():
    try:
        return jsonify(github.get_commit_activity())
    except github.GitHubError as error:
        return jsonify({"error": str(error)}), 502