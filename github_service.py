"""
GitHub API helper for NEXUS OS (Phase 7.1).

Public GitHub data needs no token. GitHub allows 60 requests per hour per
IP address without one, so every answer is cached for 10 minutes.
"""

import os
import time

import requests
from datetime import date, timedelta

GITHUB_API = "https://api.github.com"
USERNAME = os.environ.get("GITHUB_USERNAME", "SumanthMithyantha")
TIMEOUT = 10            # seconds to wait before giving up
CACHE_SECONDS = 600     # reuse an answer for 10 minutes

_cache = {}             # path -> (time saved, data)


class GitHubError(Exception):
    """Something went wrong talking to GitHub. The message is safe to show."""


def _get(path):
    """GET one GitHub API path, with caching and friendly errors."""
    now = time.time()
    hit = _cache.get(path)
    if hit and now - hit[0] < CACHE_SECONDS:
        return hit[1]

    try:
        response = requests.get(
            GITHUB_API + path,
            headers={"Accept": "application/vnd.github+json"},
            timeout=TIMEOUT,
        )
    except requests.RequestException:
        raise GitHubError("Couldn't reach GitHub. Check your connection and try again.")

    if response.status_code == 404:
        raise GitHubError("GitHub user not found.")
    if response.status_code in (403, 429):
        raise GitHubError("GitHub rate limit reached. Try again in a while.")
    if not response.ok:
        raise GitHubError(f"GitHub returned an error ({response.status_code}).")

    data = response.json()
    _cache[path] = (now, data)
    return data


def get_profile():
    """The profile fields the dashboard needs."""
    data = _get(f"/users/{USERNAME}")
    return {
        "username": data.get("login"),
        "name": data.get("name"),
        "avatar_url": data.get("avatar_url"),
        "profile_url": data.get("html_url"),
        "bio": data.get("bio"),
        "public_repos": data.get("public_repos", 0),
        "followers": data.get("followers", 0),
        "following": data.get("following", 0),
        "joined": data.get("created_at"),
    }


def get_repositories(limit=10):
    """Public repositories, most recently updated first."""
    data = _get(f"/users/{USERNAME}/repos?sort=updated&per_page={limit}")
    return [
        {
            "name": repo.get("name"),
            "description": repo.get("description"),
            "url": repo.get("html_url"),
            "language": repo.get("language"),
            "stars": repo.get("stargazers_count", 0),
            "forks": repo.get("forks_count", 0),
            "updated": repo.get("updated_at"),
            "is_fork": repo.get("fork", False),
        }
        for repo in data
    ]
def get_commit_activity(days=14):
    """Commits per day over the last `days` days, across your newest repos."""
    day_list = [
        (date.today() - timedelta(days=i)).isoformat()
        for i in range(days - 1, -1, -1)
    ]
    since = day_list[0] + "T00:00:00Z"
    counts = {}

    for repo in get_repositories(5):
        if repo["is_fork"]:
            continue
        try:
            commits = _get(
                f"/repos/{USERNAME}/{repo['name']}/commits"
                f"?author={USERNAME}&since={since}&per_page=100"
            )
        except GitHubError:
            continue  # e.g. an empty repo: skip it instead of failing everything

        for item in commits:
            day = item["commit"]["author"]["date"][:10]
            counts[day] = counts.get(day, 0) + 1

    return {
        "days": [{"date": d, "commits": counts.get(d, 0)} for d in day_list],
        "total": sum(counts.values()),
    }

if __name__ == "__main__":
    # Quick test: run  py github_service.py
    try:
        print(get_profile())
        print(get_repositories())
        print(get_commit_activity())
    except GitHubError as error:
        print("Error:", error)