"""Follow Builders feeds: daily JSON digests of AI builders on X, podcasts and blogs.

Published by https://github.com/zarazhangrui/follow-builders as static JSON on
GitHub. No key is needed. Replaces the Nitter-based X monitor, whose public
instances now answer HTTP 410.
"""

import json
import re
import time
from http.client import IncompleteRead
from urllib.error import URLError
from urllib.request import Request, urlopen


FEEDS = {
    "x": "https://raw.githubusercontent.com/zarazhangrui/follow-builders/main/feed-x.json",
    "podcasts": "https://raw.githubusercontent.com/zarazhangrui/follow-builders/main/feed-podcasts.json",
    "blogs": "https://raw.githubusercontent.com/zarazhangrui/follow-builders/main/feed-blogs.json",
}
UA = "AI-news-collector/0.2.3"
# A tweet shorter than this after removing mentions and links is a reply or a
# bare link share, not a briefing item.
MIN_TWEET_CHARS = 40


def _get_json(url: str) -> dict:
    # TLS verification is never disabled; a certificate failure is an error.
    last_error = None
    req = Request(url, headers={"User-Agent": UA})
    for attempt in range(3):
        try:
            with urlopen(req, timeout=30) as response:
                return json.loads(response.read().decode("utf-8"))
        except (URLError, IncompleteRead) as exc:
            last_error = exc
        if attempt < 2:
            time.sleep(1 + attempt)
    raise last_error


def _strip_tweet(text: str) -> str:
    text = re.sub(r"https?://\S+", "", text or "")
    text = re.sub(r"(^|\s)@\w+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _tweet_title(text: str, max_length: int = 110) -> str:
    first = next((line.strip() for line in (text or "").splitlines() if line.strip()), "")
    first = _strip_tweet(first) or _strip_tweet(text)
    if len(first) <= max_length:
        return first
    return first[: max_length - 1].rstrip(" ,.;:") + "…"


def _first(entry: dict, *keys):
    for key in keys:
        if entry.get(key):
            return entry[key]
    return None


def fetch(config: dict, window_start, window_end) -> list[dict]:
    selected_feeds = config.get("feeds") or ["x", "podcasts", "blogs"]
    include_replies = bool(config.get("include_replies", False))
    items = []

    if "x" in selected_feeds:
        data = _get_json(FEEDS["x"])
        for builder in data.get("x", []):
            handle = builder.get("handle")
            for tweet in builder.get("tweets", []):
                text = tweet.get("text") or ""
                body = _strip_tweet(text)
                if not include_replies and (text.lstrip().startswith("@") or len(body) < MIN_TWEET_CHARS):
                    continue
                items.append(
                    {
                        "title": _tweet_title(text),
                        "summary": body,
                        "content": text,
                        "url": tweet.get("url"),
                        "author": builder.get("name"),
                        "author_handle": handle,
                        "builder": builder.get("name"),
                        "source_name": f"Follow Builders · {builder.get('name') or handle}",
                        "source": "Follow Builders",
                        "source_type": "x",
                        "platform": "x",
                        "published_at": _first(tweet, "createdAt", "created_at", "publishedAt"),
                        "like_count": tweet.get("likes"),
                        "repost_count": tweet.get("retweets"),
                        "reply_count": tweet.get("replies"),
                        "category": "builder-update",
                        "raw_feed": "x",
                    }
                )

    if "podcasts" in selected_feeds:
        data = _get_json(FEEDS["podcasts"])
        for podcast in data.get("podcasts", []):
            items.append(
                {
                    "title": podcast.get("title") or podcast.get("name"),
                    "summary": podcast.get("summary"),
                    "content": podcast.get("transcript"),
                    "url": podcast.get("url"),
                    "author": podcast.get("name"),
                    "source_name": f"Follow Builders · {podcast.get('name') or 'podcast'}",
                    "source": "Follow Builders",
                    "source_type": "podcast",
                    "platform": "youtube" if "youtube.com" in (podcast.get("url") or "") else "web",
                    "published_at": _first(podcast, "publishedAt", "published_at", "createdAt"),
                    "category": "podcast",
                    "raw_feed": "podcasts",
                }
            )

    if "blogs" in selected_feeds:
        data = _get_json(FEEDS["blogs"])
        for blog in data.get("blogs", []):
            items.append(
                {
                    "title": blog.get("title"),
                    "summary": blog.get("summary"),
                    "content": blog.get("content"),
                    "url": blog.get("url"),
                    "author": blog.get("name") or blog.get("source"),
                    "source_name": blog.get("name") or "Follow Builders",
                    "source": "Follow Builders",
                    "source_type": "blog",
                    "platform": "web",
                    "published_at": _first(blog, "publishedAt", "published_at", "createdAt"),
                    "category": "official-blog",
                    "raw_feed": "blogs",
                }
            )

    return [item for item in items if item.get("title") and item.get("url")]
