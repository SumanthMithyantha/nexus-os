"""
News helper for NEXUS OS (Phase 7.3).

Reads public RSS feeds: no API key and no signup. Each topic has a list of
feeds that are tried in order, so one broken source doesn't empty a section.
Answers are cached for 15 minutes.
"""

import time
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

import requests

FEEDS = {
    "tech": [
        ("Hacker News", "https://news.ycombinator.com/rss"),
        ("TechCrunch", "https://techcrunch.com/feed/"),
    ],
    "ai": [
        ("TechCrunch AI", "https://techcrunch.com/category/artificial-intelligence/feed/"),
    ],
    "security": [
        ("BleepingComputer", "https://www.bleepingcomputer.com/feed/"),
    ],
}

TIMEOUT = 10            # seconds to wait before giving up
CACHE_SECONDS = 900     # reuse an answer for 15 minutes
HEADLINES = 5           # headlines per section
HEADERS = {"User-Agent": "NEXUS-OS/1.0 (personal dashboard)"}

_cache = {}             # topic -> (time saved, data)


class NewsError(Exception):
    """Something went wrong getting the news. The message is safe to show."""


def _read_feed(source, url):
    """Download one RSS feed and return its newest headlines."""
    response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    response.raise_for_status()

    root = ET.fromstring(response.content)
    stories = []

    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()

        # Only web links. This keeps odd feed data from becoming a bad link.
        if not title or not link.startswith(("http://", "https://")):
            continue

        published = None
        raw_date = item.findtext("pubDate")
        if raw_date:
            try:
                published = parsedate_to_datetime(raw_date).isoformat()
            except (TypeError, ValueError):
                published = None

        stories.append({
            "title": title,
            "url": link,
            "source": source,
            "published": published,
        })

        if len(stories) == HEADLINES:
            break

    return stories


def get_news(topic):
    """Headlines for 'tech', 'ai' or 'security'."""
    if topic not in FEEDS:
        raise NewsError("Unknown news topic.")

    now = time.time()
    hit = _cache.get(topic)
    if hit and now - hit[0] < CACHE_SECONDS:
        return hit[1]

    for source, url in FEEDS[topic]:
        try:
            stories = _read_feed(source, url)
        except (requests.RequestException, ET.ParseError):
            continue            # this feed is down: try the next one
        if stories:
            _cache[topic] = (now, stories)
            return stories

    raise NewsError("Couldn't load the news right now. Try again in a while.")


if __name__ == "__main__":
    # Quick test: run  py news_service.py
    for name in FEEDS:
        print("==", name)
        try:
            for story in get_news(name):
                print("  -", story["source"], "|", story["title"])
        except NewsError as error:
            print("  Error:", error)