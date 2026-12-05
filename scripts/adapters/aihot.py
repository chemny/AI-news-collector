import json
import gzip
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen


# AIHOT v1 is the current public, anonymous read-only API.  The older
# /api/public endpoint used `since` and `take`; v1 uses rolling windows and
# cursor pagination, and provides structured source/link attribution.
BASE_URL = "https://aihot.news/api/v1"
# Identify as this collector, not as the AIHOT Skill: the server retires
# old "aihot-skill/<version>" agents (HTTP 410 skill_retired) by name.
UA = "AI-news-collector/0.2.3"


def _get_json(url: str) -> dict:
    # Fail closed on TLS errors; never disable certificate verification.
    req = Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    with urlopen(req, timeout=30) as response:
        payload = response.read()
        if response.headers.get("Content-Encoding") == "gzip":
            payload = gzip.decompress(payload)
        return json.loads(payload.decode("utf-8"))


def _utcnow():
    return datetime.now(timezone.utc)


def _pause_between_pages():
    # Distinct cursor pages are not polling; remain below the IP rate limit.
    time.sleep(1.1)


def _published_time(item):
    value = item.get("publishedAt") or item.get("discoveredAt")
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else None
    except (ValueError, TypeError):
        return None


def _as_source_name(value) -> str:
    if isinstance(value, dict):
        return value.get("name") or "AIHOT"
    return value or "AIHOT"


def _normalize_item(item: dict) -> dict:
    """Flatten the v1 public item while retaining v1 attribution fields."""
    item = dict(item)
    links = item.get("links") or {}
    item["source_metadata"] = item.get("source")
    item["title_en"] = item.get("originalTitle") or item.get("title_en")
    item["source_name"] = _as_source_name(item.get("source"))
    item["source"] = item["source_name"]
    item["url"] = links.get("original") or links.get("aihot") or item.get("url")
    item["permalink"] = links.get("aihot") or item.get("permalink")
    if item.get("score") is not None:
        item["external_score"] = item["score"]
        item["external_score_provider"] = "aihot"
    if item.get("selected") is not None:
        item["external_selected"] = item["selected"]
    return item


def fetch(config: dict, window_start, window_end) -> list[dict]:
    if window_start.tzinfo is None or window_end.tzinfo is None or window_start >= window_end:
        raise ValueError("AIHOT requires an increasing, timezone-aware collection window")
    mode = config.get("mode", "selected")
    if mode == "daily":
        data = _get_json(f"{BASE_URL}/dailies/latest")
        report = data.get("report") or {}
        items = []
        for section in report.get("sections", []):
            for item in section.get("items", []):
                item = dict(item)
                item["category"] = item.get("category") or section.get("label")
                item["raw_daily_date"] = report.get("date")
                item["publishedAt"] = item.get("publishedAt") or report.get("generatedAt")
                items.append(_normalize_item(item))
        for item in report.get("flashes", []):
            item = dict(item)
            item["category"] = item.get("category") or "flash"
            item["raw_daily_date"] = report.get("date")
            item["publishedAt"] = item.get("publishedAt") or report.get("generatedAt")
            items.append(_normalize_item(item))
        return items

    # Rolling server windows are relative to NOW, not the requested end date.
    # Use a margin so a rolling 24h request does not lose its oldest seconds.
    now = _utcnow()
    if window_start < now - timedelta(days=7):
        raise ValueError("AIHOT items only covers the last 7 days; requested history is unavailable")
    params = {
        "mode": mode,
        "limit": min(100, max(1, int(config.get("take", config.get("limit", 100))))),
        "window": "24h" if window_start > now - timedelta(hours=24) + timedelta(minutes=1) else "7d",
        "by": config.get("by", "published"),
    }
    if config.get("category"):
        params["category"] = config["category"]
    if config.get("q"):
        params["q"] = config["q"]

    items, seen_ids, seen_cursors = [], set(), set()
    max_pages = max(1, int(config.get("max_pages", 100)))
    for page_number in range(max_pages):
        data = _get_json(f"{BASE_URL}/items?{urlencode(params)}")
        rows = data.get("items")
        if not isinstance(rows, list):
            raise RuntimeError("AIHOT response has no valid items list")
        for item in rows:
            identity = item.get("id")
            if identity and identity in seen_ids:
                continue
            if identity:
                seen_ids.add(identity)
            items.append(_normalize_item(item))
        # With published ordering, a fully older page is enough; collect.py
        # applies the exact start/end filter, including the requested end date.
        dates = [_published_time(item) for item in rows]
        if params["by"] == "published" and dates and all(d is not None and d < window_start for d in dates):
            return items
        page = data.get("page")
        if not isinstance(page, dict) or not isinstance(page.get("hasMore"), bool):
            raise RuntimeError("AIHOT response has no valid pagination metadata")
        if not page["hasMore"]:
            return items
        cursor = page.get("nextCursor")
        if not isinstance(cursor, str) or not cursor or cursor in seen_cursors:
            raise RuntimeError("AIHOT pagination cursor is missing or repeated; collection incomplete")
        if page_number + 1 == max_pages:
            raise RuntimeError("AIHOT page budget exhausted; collection incomplete")
        seen_cursors.add(cursor)
        params["cursor"] = cursor
        _pause_between_pages()
    return items
