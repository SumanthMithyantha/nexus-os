"""
Phase 7 tests: GitHub, weather, news and quote helpers, plus their routes.

No test touches the internet. requests.get is replaced with fakes, and a
safety net makes any forgotten real network call fail loudly.
Run:  py -m pytest tests/test_phase7.py -v
"""

import os
import sys
import time
from datetime import date, timedelta

import pytest
import requests
from flask import Flask

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import github_service as gh        # noqa: E402
import weather_service as ws       # noqa: E402
import news_service as ns          # noqa: E402
import quotes_service as qs        # noqa: E402
import github_routes               # noqa: E402
import weather_routes              # noqa: E402
import news_routes                 # noqa: E402
import quotes_routes               # noqa: E402


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
class FakeResponse:
    """Just enough of requests.Response for our helpers."""

    def __init__(self, data=None, status=200, content=b""):
        self._data = data
        self.status_code = status
        self.ok = status < 400
        self.content = content

    def json(self):
        return self._data

    def raise_for_status(self):
        if not self.ok:
            raise requests.HTTPError(str(self.status_code))


def sequence_get(*results, calls=None):
    """A fake requests.get that returns (or raises) each result in turn."""
    items = list(results)

    def get(url, **kwargs):
        if calls is not None:
            calls.append(url)
        item = items.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    return get


@pytest.fixture(autouse=True)
def isolate(monkeypatch):
    """Block the real network, skip retry pauses, and start every test with empty caches."""

    def no_network(*args, **kwargs):
        raise AssertionError("a test tried to use the real network")

    monkeypatch.setattr(requests, "get", no_network)
    monkeypatch.setattr(time, "sleep", lambda seconds: None)

    gh._cache.clear()
    ns._cache.clear()
    ws._cache.update(time=0, data=None)
    qs._cache.update(day=None, data=None)


# --------------------------------------------------------------------------- #
# GitHub
# --------------------------------------------------------------------------- #
PROFILE_JSON = {
    "login": "SumanthMithyantha",
    "name": None,
    "avatar_url": "https://example.com/a.png",
    "html_url": "https://github.com/SumanthMithyantha",
    "bio": None,
    "public_repos": 1,
    "followers": 1,
    "following": 2,
    "created_at": "2026-05-14T09:11:23Z",
}


def test_github_profile_maps_fields(monkeypatch):
    monkeypatch.setattr(requests, "get", sequence_get(FakeResponse(PROFILE_JSON)))
    profile = gh.get_profile()
    assert profile["username"] == "SumanthMithyantha"
    assert profile["public_repos"] == 1 and profile["following"] == 2
    assert profile["profile_url"] == "https://github.com/SumanthMithyantha"


def test_github_answers_are_cached(monkeypatch):
    calls = []
    monkeypatch.setattr(requests, "get", sequence_get(FakeResponse(PROFILE_JSON), calls=calls))
    gh.get_profile()
    gh.get_profile()   # a second real call would hit an empty sequence and fail
    assert len(calls) == 1


def test_github_user_not_found(monkeypatch):
    monkeypatch.setattr(requests, "get", sequence_get(FakeResponse(status=404)))
    with pytest.raises(gh.GitHubError, match="not found"):
        gh.get_profile()


def test_github_rate_limit(monkeypatch):
    monkeypatch.setattr(requests, "get", sequence_get(FakeResponse(status=403)))
    with pytest.raises(gh.GitHubError, match="rate limit"):
        gh.get_profile()


def test_github_network_failure_becomes_friendly_error(monkeypatch):
    monkeypatch.setattr(requests, "get", sequence_get(requests.ConnectionError("reset")))
    with pytest.raises(gh.GitHubError, match="reach GitHub"):
        gh.get_profile()


def test_github_repositories_map_fields(monkeypatch):
    repos = [{
        "name": "nexus-os", "description": "AI enabled task handling",
        "html_url": "https://github.com/SumanthMithyantha/nexus-os",
        "language": "Python", "stargazers_count": 0, "forks_count": 0,
        "updated_at": "2026-12-09T10:32:29Z", "fork": False,
    }]
    monkeypatch.setattr(requests, "get", sequence_get(FakeResponse(repos)))
    result = gh.get_repositories()
    assert result[0]["name"] == "nexus-os" and result[0]["language"] == "Python"
    assert result[0]["is_fork"] is False


def test_commit_activity_counts_per_day_and_skips_forks_and_empty_repos(monkeypatch):
    today = date.today().isoformat()
    monkeypatch.setattr(gh, "get_repositories", lambda limit=10: [
        {"name": "mine", "is_fork": False},
        {"name": "forked", "is_fork": True},
        {"name": "empty", "is_fork": False},
    ])

    paths = []

    def fake_api(path):
        paths.append(path)
        if "/empty/" in path:
            raise gh.GitHubError("Git Repository is empty.")
        return [{"commit": {"author": {"date": today + "T10:00:00Z"}}},
                {"commit": {"author": {"date": today + "T11:00:00Z"}}}]

    monkeypatch.setattr(gh, "_get", fake_api)

    result = gh.get_commit_activity(14)
    assert len(result["days"]) == 14
    assert result["days"][0]["date"] == (date.today() - timedelta(days=13)).isoformat()
    assert result["days"][-1] == {"date": today, "commits": 2}
    assert result["total"] == 2
    assert not any("forked" in p for p in paths)


# --------------------------------------------------------------------------- #
# Weather
# --------------------------------------------------------------------------- #
WEATHER_JSON = {
    "current": {"temperature_2m": 31.6, "relative_humidity_2m": 32,
                "weather_code": 3, "wind_speed_10m": 5.8},
    "daily": {"time": ["2026-12-14", "2026-12-15"],
              "temperature_2m_max": [31.6, 31.1],
              "temperature_2m_min": [18.5, 19.3],
              "weather_code": [3, 2]},
}


def test_weather_describe_codes():
    assert ws.describe(0) == "Clear sky"
    assert ws.describe(3) == "Overcast"
    assert ws.describe(999) == "Unknown"


def test_weather_maps_current_and_forecast(monkeypatch):
    monkeypatch.setattr(requests, "get", sequence_get(FakeResponse(WEATHER_JSON)))
    data = ws.get_weather()
    assert data["temperature"] == 31.6 and data["humidity"] == 32 and data["wind"] == 5.8
    assert data["condition"] == "Overcast"
    assert len(data["forecast"]) == 2
    assert data["forecast"][1]["condition"] == "Partly cloudy"


def test_weather_is_cached(monkeypatch):
    calls = []
    monkeypatch.setattr(requests, "get", sequence_get(FakeResponse(WEATHER_JSON), calls=calls))
    ws.get_weather()
    ws.get_weather()
    assert len(calls) == 1


def test_weather_retries_once_after_a_network_hiccup(monkeypatch):
    calls = []
    monkeypatch.setattr(requests, "get", sequence_get(
        requests.ConnectionError("reset"), FakeResponse(WEATHER_JSON), calls=calls))
    assert ws.get_weather()["city"] == ws.CITY
    assert len(calls) == 2


def test_weather_gives_up_after_two_failures(monkeypatch):
    calls = []
    monkeypatch.setattr(requests, "get", sequence_get(
        requests.ConnectionError("a"), requests.ConnectionError("b"), calls=calls))
    with pytest.raises(ws.WeatherError, match="reach"):
        ws.get_weather()
    assert len(calls) == 2


def test_weather_service_error_status(monkeypatch):
    monkeypatch.setattr(requests, "get", sequence_get(FakeResponse(status=500)))
    with pytest.raises(ws.WeatherError, match="500"):
        ws.get_weather()


def test_weather_unexpected_data_shape(monkeypatch):
    monkeypatch.setattr(requests, "get", sequence_get(FakeResponse({"nothing": "useful"})))
    with pytest.raises(ws.WeatherError, match="unexpected"):
        ws.get_weather()


# --------------------------------------------------------------------------- #
# News
# --------------------------------------------------------------------------- #
def rss(*items):
    """Build a tiny RSS feed from (title, link, date) tuples."""
    body = "".join(
        f"<item><title>{t}</title><link>{l}</link><pubDate>{d}</pubDate></item>"
        for t, l, d in items
    )
    return f'<?xml version="1.0"?><rss><channel>{body}</channel></rss>'.encode()


GOOD_STORY = ("Good story", "https://example.com/a", "Sun, 13 Dec 2026 23:31:19 +0000")


def test_news_parses_a_feed(monkeypatch):
    monkeypatch.setattr(requests, "get", sequence_get(FakeResponse(content=rss(GOOD_STORY))))
    stories = ns.get_news("ai")
    assert stories == [{
        "title": "Good story",
        "url": "https://example.com/a",
        "source": ns.FEEDS["ai"][0][0],
        "published": "2026-12-13T23:31:19+00:00",
    }]


def test_news_keeps_only_web_links(monkeypatch):
    feed = rss(("Bad", "javascript:alert(1)", "Sun, 13 Dec 2026 23:31:19 +0000"), GOOD_STORY)
    monkeypatch.setattr(requests, "get", sequence_get(FakeResponse(content=feed)))
    stories = ns.get_news("security")
    assert [s["title"] for s in stories] == ["Good story"]


def test_news_bad_date_becomes_none(monkeypatch):
    feed = rss(("Undated", "https://example.com/b", "not a date"))
    monkeypatch.setattr(requests, "get", sequence_get(FakeResponse(content=feed)))
    assert ns.get_news("ai")[0]["published"] is None


def test_news_limits_headlines(monkeypatch):
    feed = rss(*[(f"Story {i}", f"https://example.com/{i}", "Sun, 13 Dec 2026 23:31:19 +0000")
                 for i in range(ns.HEADLINES + 3)])
    monkeypatch.setattr(requests, "get", sequence_get(FakeResponse(content=feed)))
    assert len(ns.get_news("ai")) == ns.HEADLINES


def test_news_falls_back_to_the_next_feed(monkeypatch):
    first = ns.FEEDS["tech"][0][1]
    second_name = ns.FEEDS["tech"][1][0]
    second = ns.FEEDS["tech"][1][1]
    answers = {first: requests.ConnectionError("down"),
               second: FakeResponse(content=rss(GOOD_STORY))}

    def get(url, **kwargs):
        answer = answers[url]
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(requests, "get", get)
    stories = ns.get_news("tech")
    assert stories[0]["source"] == second_name


def test_news_broken_feed_data_is_skipped(monkeypatch):
    # Every tech feed returns text that isn't valid XML.
    monkeypatch.setattr(requests, "get", lambda url, **kw: FakeResponse(content=b"<rss><oops"))
    with pytest.raises(ns.NewsError, match="Couldn't load"):
        ns.get_news("tech")


def test_news_all_feeds_down(monkeypatch):
    def down(url, **kwargs):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(requests, "get", down)
    with pytest.raises(ns.NewsError, match="Couldn't load"):
        ns.get_news("security")


def test_news_unknown_topic():
    with pytest.raises(ns.NewsError, match="Unknown news topic"):
        ns.get_news("sports")


def test_news_is_cached(monkeypatch):
    calls = []
    monkeypatch.setattr(requests, "get",
                        sequence_get(FakeResponse(content=rss(GOOD_STORY)), calls=calls))
    ns.get_news("ai")
    ns.get_news("ai")
    assert len(calls) == 1


# --------------------------------------------------------------------------- #
# Quotes
# --------------------------------------------------------------------------- #
def test_quote_from_zenquotes(monkeypatch):
    monkeypatch.setattr(requests, "get", sequence_get(
        FakeResponse([{"q": "Keep going.", "a": "Someone"}])))
    assert qs.get_quote() == {"quote": "Keep going.", "author": "Someone",
                              "source": "ZenQuotes", "fallback": False}


def test_quote_is_cached_for_the_day(monkeypatch):
    calls = []
    monkeypatch.setattr(requests, "get", sequence_get(
        FakeResponse([{"q": "One.", "a": "A"}]), calls=calls))
    first = qs.get_quote()
    second = qs.get_quote()
    assert first == second and len(calls) == 1


def test_quote_retries_after_a_hiccup(monkeypatch):
    monkeypatch.setattr(requests, "get", sequence_get(
        requests.ConnectionError("reset"), FakeResponse([{"q": "Again.", "a": "B"}])))
    assert qs.get_quote()["source"] == "ZenQuotes"


def test_quote_falls_back_when_zenquotes_is_down(monkeypatch):
    def down(url, **kwargs):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(requests, "get", down)
    result = qs.get_quote()
    assert result["fallback"] is True and result["source"] == "NEXUS OS"
    assert result["quote"] in [text for text, author in qs.FALLBACK_QUOTES]
    # The fallback is not cached, so ZenQuotes is tried again next time.
    assert qs._cache["data"] is None


@pytest.mark.parametrize("bad", [{"error": "x"}, [], [{"q": "", "a": "A"}], [{"a": "A"}]])
def test_quote_bad_data_falls_back(monkeypatch, bad):
    monkeypatch.setattr(requests, "get", lambda url, **kw: FakeResponse(bad))
    assert qs.get_quote()["fallback"] is True


# --------------------------------------------------------------------------- #
# Routes
# --------------------------------------------------------------------------- #
def make_app():
    app = Flask(__name__)
    app.secret_key = "test"
    for blueprint in (github_routes.github_bp, weather_routes.weather_bp,
                      news_routes.news_bp, quotes_routes.quotes_bp):
        app.register_blueprint(blueprint)
    return app


@pytest.fixture()
def client():
    test_client = make_app().test_client()
    with test_client.session_transaction() as sess:
        sess["user"] = "tester"
    return test_client


@pytest.fixture()
def anonymous_client():
    return make_app().test_client()


PHASE7_PATHS = [
    "/api/github/profile", "/api/github/repos", "/api/github/activity",
    "/api/weather", "/api/news/tech", "/api/quote",
]


@pytest.mark.parametrize("path", PHASE7_PATHS)
def test_routes_require_login(anonymous_client, path):
    response = anonymous_client.get(path)
    assert response.status_code == 401
    assert response.get_json() == {"error": "Unauthorized"}


def test_github_routes_return_data(client, monkeypatch):
    monkeypatch.setattr(gh, "get_profile", lambda: {"username": "x"})
    monkeypatch.setattr(gh, "get_repositories", lambda limit=10: [{"name": "r"}])
    monkeypatch.setattr(gh, "get_commit_activity", lambda days=14: {"total": 3, "days": []})
    assert client.get("/api/github/profile").get_json() == {"username": "x"}
    assert client.get("/api/github/repos").get_json() == [{"name": "r"}]
    assert client.get("/api/github/activity").get_json()["total"] == 3


def test_github_route_failure_is_502(client, monkeypatch):
    def boom():
        raise gh.GitHubError("boom")

    monkeypatch.setattr(gh, "get_profile", boom)
    response = client.get("/api/github/profile")
    assert response.status_code == 502 and response.get_json() == {"error": "boom"}


def test_weather_route(client, monkeypatch):
    monkeypatch.setattr(ws, "get_weather", lambda: {"city": "Mysuru"})
    assert client.get("/api/weather").get_json() == {"city": "Mysuru"}

    def boom():
        raise ws.WeatherError("no weather")

    monkeypatch.setattr(ws, "get_weather", boom)
    assert client.get("/api/weather").status_code == 502


def test_news_route(client, monkeypatch):
    monkeypatch.setattr(ns, "get_news", lambda topic: [{"title": topic}])
    assert client.get("/api/news/ai").get_json() == [{"title": "ai"}]

    def boom(topic):
        raise ns.NewsError("Couldn't load the news right now. Try again in a while.")

    monkeypatch.setattr(ns, "get_news", boom)
    assert client.get("/api/news/ai").status_code == 502


def test_news_route_unknown_topic_is_404(client):
    response = client.get("/api/news/sports")
    assert response.status_code == 404
    assert response.get_json() == {"error": "Unknown news topic."}


def test_quote_route(client, monkeypatch):
    monkeypatch.setattr(qs, "get_quote", lambda: {"quote": "Q", "author": "A"})