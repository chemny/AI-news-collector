import json
import re
import ssl
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from pathlib import Path
from urllib.parse import quote, urljoin, urlsplit
from urllib.request import Request, urlopen
from urllib.error import URLError
from xml.etree import ElementTree as ET

try:
    import yaml
except ImportError:
    yaml = None


VENDOR_DIR = Path(__file__).resolve().parents[2] / "vendor/news-aggregator"
import sys

sys.path.insert(0, str(VENDOR_DIR))
from rss_parser import parse_rss_content


UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"

AI_NEWSLETTER_SOURCES = [
    ("Latent Space AINews", "https://www.latent.space/feed"),
    ("Interconnects", "https://www.interconnects.ai/feed"),
    ("One Useful Thing", "https://www.oneusefulthing.org/feed"),
    ("ChinAI", "https://chinai.substack.com/feed"),
    ("Memia", "https://memia.substack.com/feed"),
    ("AI to ROI", "https://ai2roi.substack.com/feed"),
    ("KDnuggets", "https://www.kdnuggets.com/feed"),
]

DEFAULT_AI_KEYWORDS = "AI,artificial intelligence,LLM,agent,OpenAI,Claude,GPT,Gemini,Anthropic,MCP"

WEB_MONITOR_PATH_HINTS = (
    "news",
    "blog",
    "research",
    "release",
    "releases",
    "announcement",
    "announcements",
    "changelog",
    "updates",
    "product",
    "docs",
    "model",
    "models",
    "api",
    "posts",
    "articles",
)

WEB_MONITOR_SKIP_HINTS = (
    "privacy",
    "terms",
    "careers",
    "jobs",
    "login",
    "signin",
    "signup",
    "contact",
    "about",
    "pricing",
    "cookie",
)

WEB_MONITOR_SKIP_TITLES = {
    "news",
    "research",
    "blog",
    "docs",
    "documentation",
    "api",
    "products",
    "product",
    "overview",
    "platform",
    "company",
    "developers",
}

WEB_MONITOR_DATE_RE = re.compile(
    r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\s+\d{1,2},\s+20\d{2}\b|"
    r"\b20\d{2}[/-]\d{1,2}[/-]\d{1,2}\b",
    flags=re.I,
)

WEB_MONITOR_CATEGORY_PREFIXES = (
    "Announcements",
    "Announcement",
    "Product",
    "Policy",
    "Research",
    "Alignment",
    "Interpretability",
    "Economic Research",
    "Societal Impacts",
    "Science",
    "Agents",
    "Claude Code",
    "Enterprise AI",
    "Product announcements",
)

WEB_MONITOR_SITE_RULES = {
    "anthropic-newsroom": {
        "path_hints": ("news",),
        "strict_path": True,
        "deep": True,
        "candidate_multiplier": 3,
    },
    "anthropic-research": {
        "path_hints": ("research",),
        "skip_path_contains": ("/research/team/",),
        "strict_path": True,
        "deep": True,
        "candidate_multiplier": 4,
    },
    "claude-blog": {
        "path_hints": ("blog",),
        "skip_path_contains": ("/blog/category/",),
        "strict_path": True,
        "deep": True,
        "list_max_bytes": 520_000,
        "candidate_multiplier": 3,
    },
    "deepseek-news": {
        "path_hints": ("news", "api", "models", "download"),
    },
    "qwen-blog": {
        "path_hints": ("blog", "posts", "releases", "Qwen", "qwen"),
    },
    "zhipu-ai-news": {
        "path_hints": ("news", "blog", "docs", "api", "models"),
    },
    "moonshot-news": {
        "path_hints": ("news", "blog", "docs", "api", "kimi"),
    },
    "minimax-news": {
        "path_hints": ("news", "blog", "docs", "api", "models"),
    },
    "volcengine-ark": {
        "path_hints": ("ark", "docs", "updates", "release", "models"),
    },
    "modelscope": {
        "path_hints": ("news", "blog", "models", "studios", "datasets", "github.com/modelscope"),
    },
}


def _fetch_bytes(url: str, timeout: int = 20) -> bytes:
    req = Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
    try:
        with urlopen(req, timeout=timeout) as response:
            return response.read()
    except (ssl.SSLCertVerificationError, URLError) as exc:
        reason = getattr(exc, "reason", exc)
        if not isinstance(reason, ssl.SSLCertVerificationError):
            raise
        context = ssl._create_unverified_context()
        with urlopen(req, timeout=timeout, context=context) as response:
            return response.read()


def _fetch_text_limited(url: str, timeout: int = 8, max_bytes: int = 260_000) -> str:
    req = Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
    try:
        with urlopen(req, timeout=timeout) as response:
            return response.read(max_bytes).decode("utf-8", errors="ignore")
    except (ssl.SSLCertVerificationError, URLError) as exc:
        reason = getattr(exc, "reason", exc)
        if not isinstance(reason, ssl.SSLCertVerificationError):
            raise
        context = ssl._create_unverified_context()
        with urlopen(req, timeout=timeout, context=context) as response:
            return response.read(max_bytes).decode("utf-8", errors="ignore")


def _fetch_json(url: str, timeout: int = 20) -> dict:
    return json.loads(_fetch_bytes(url, timeout).decode("utf-8"))


def _within_window(item: dict, window_start, window_end) -> bool:
    value = item.get("published_at") or item.get("time")
    if not value:
        return True
    try:
        if isinstance(value, str) and value.lower() in {"today", "hot", "real-time"}:
            return True
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except Exception:
        try:
            dt = parsedate_to_datetime(str(value))
        except Exception:
            return True
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return window_start <= dt.astimezone(window_start.tzinfo) <= window_end


def _filter(items: list[dict], keyword: str | None, window_start, window_end, limit: int) -> list[dict]:
    if keyword:
        keywords = [part.strip().lower() for part in keyword.split(",") if part.strip()]
        items = [
            item
            for item in items
            if any(word in (item.get("title", "") + " " + item.get("summary", "")).lower() for word in keywords)
        ]
    items = [item for item in items if _within_window(item, window_start, window_end)]
    return items[:limit]


def fetch_hackernews(limit: int, keyword: str | None, window_start, window_end) -> list[dict]:
    items = []
    timestamp = int(window_start.timestamp())
    keyword = keyword or DEFAULT_AI_KEYWORDS
    if keyword:
        query = quote(" OR ".join(part.strip() for part in keyword.split(",") if part.strip()))
        url = f"https://hn.algolia.com/api/v1/search_by_date?tags=story&numericFilters=created_at_i>{timestamp}&hitsPerPage={limit * 2}&query={query}"
    else:
        url = f"https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage={limit * 2}"
    try:
        data = _fetch_json(url)
        for hit in data.get("hits", []):
            item_id = hit.get("objectID")
            items.append(
                {
                    "source": "Hacker News",
                    "source_name": "Hacker News",
                    "title": hit.get("title") or hit.get("story_title"),
                    "url": hit.get("url") or f"https://news.ycombinator.com/item?id={item_id}",
                    "summary": hit.get("story_text") or hit.get("comment_text") or "",
                    "published_at": datetime.fromtimestamp(hit.get("created_at_i", 0), timezone.utc).isoformat()
                    if hit.get("created_at_i")
                    else hit.get("created_at"),
                    "heat": f"{hit.get('points', 0)} points",
                    "like_count": hit.get("points"),
                    "comment_count": hit.get("num_comments"),
                    "engagement_raw": {
                        "points": hit.get("points"),
                        "comments": hit.get("num_comments"),
                    },
                    "source_type": "news",
                    "platform": "web",
                    "source_tags": ["hacker-news"],
                }
            )
    except Exception:
        pass
    if items:
        return _filter(items, keyword=None, window_start=window_start, window_end=window_end, limit=limit)

    try:
        html = _fetch_bytes("https://news.ycombinator.com/news").decode("utf-8", errors="ignore")
    except Exception:
        return []
    import re

    rows = re.findall(r'<tr class="athing" id="(\d+)">([\s\S]*?)</tr>', html)
    scores = dict(re.findall(r'<span class="score" id="score_(\d+)">([^<]+)</span>', html))
    for item_id, row in rows:
        title_match = re.search(r'<span class="titleline"><a href="([^"]+)">([\s\S]*?)</a>', row)
        if not title_match:
            continue
        href, title = title_match.groups()
        title = re.sub(r"<[^>]+>", "", title)
        if href.startswith("item?id="):
            href = "https://news.ycombinator.com/" + href
        items.append(
            {
                "source": "Hacker News",
                "source_name": "Hacker News",
                "title": title,
                "url": href,
                "summary": "",
                "published_at": None,
                "heat": scores.get(item_id, "0 points"),
                "like_count": scores.get(item_id, "0 points"),
                "engagement_raw": {"score": scores.get(item_id, "0 points")},
                "source_type": "news",
                "platform": "web",
                "source_tags": ["hacker-news"],
            }
        )
    return _filter(items, keyword=keyword, window_start=window_start, window_end=window_end, limit=limit)


def fetch_github(limit: int, keyword: str | None, window_start, window_end) -> list[dict]:
    url = "https://github.com/trending"
    if keyword:
        primary = keyword.split(",")[0].strip()
        url = f"https://github.com/topics/{quote(primary)}?o=desc&s=updated"
    try:
        html = _fetch_bytes(url).decode("utf-8", errors="ignore")
    except Exception:
        return []

    import re

    items = []
    for match in re.finditer(r'<article[\s\S]*?</article>', html):
        block = match.group(0)
        repo_match = re.search(r'href="/([^"/]+/[^"/]+)"', block)
        if not repo_match:
            continue
        repo = repo_match.group(1)
        desc_match = re.search(r'<p[^>]*>([\s\S]*?)</p>', block)
        desc = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", desc_match.group(1))).strip() if desc_match else ""
        star_match = re.search(r'href="/' + re.escape(repo) + r'/stargazers"[^>]*>([\s\S]*?)</a>', block)
        stars = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", star_match.group(1))).strip() if star_match else ""
        fork_match = re.search(r'href="/' + re.escape(repo) + r'/forks"[^>]*>([\s\S]*?)</a>', block)
        forks = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", fork_match.group(1))).strip() if fork_match else ""
        items.append(
            {
                "source": "GitHub Trending",
                "source_name": "GitHub Trending",
                "title": f"{repo} - {desc}" if desc else repo,
                "url": f"https://github.com/{repo}",
                "summary": desc,
                "published_at": None,
                "heat": f"{stars} stars" if stars else None,
                "like_count": stars,
                "repost_count": forks,
                "engagement_raw": {"stars": stars, "forks": forks},
                "source_type": "github",
                "platform": "github",
                "source_tags": ["github-trending"],
            }
        )
    return _filter(items, keyword=keyword if not keyword else None, window_start=window_start, window_end=window_end, limit=limit)


def fetch_arxiv(limit: int, keyword: str | None, window_start, window_end) -> list[dict]:
    cats = "cat:cs.AI+OR+cat:cs.CL+OR+cat:cs.LG"
    query = quote(keyword.split(",")[0].strip()) if keyword else cats
    search_query = f"all:{query}" if keyword else cats
    url = f"https://export.arxiv.org/api/query?search_query={search_query}&sortBy=submittedDate&sortOrder=descending&max_results={limit * 2}"
    try:
        xml = _fetch_bytes(url, timeout=45)
    except Exception:
        return []
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return []
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    items = []
    for entry in root.findall("atom:entry", ns):
        title = (entry.findtext("atom:title", default="", namespaces=ns) or "").replace("\n", " ").strip()
        summary = (entry.findtext("atom:summary", default="", namespaces=ns) or "").replace("\n", " ").strip()
        published = entry.findtext("atom:published", default="", namespaces=ns)
        link = ""
        for link_node in entry.findall("atom:link", ns):
            if link_node.attrib.get("rel") == "alternate":
                link = link_node.attrib.get("href", "")
                break
        items.append(
            {
                "source": "arXiv",
                "source_name": "arXiv",
                "title": title,
                "url": link,
                "summary": summary,
                "published_at": published,
                "heat": None,
                "source_type": "paper",
                "platform": "web",
                "source_tags": ["arxiv"],
            }
        )
    return _filter(items, keyword=None, window_start=window_start, window_end=window_end, limit=limit)


def fetch_rss(url: str, name: str, limit: int, keyword: str | None, window_start, window_end) -> list[dict]:
    try:
        items = parse_rss_content(_fetch_bytes(url), name, limit * 2)
    except Exception:
        return []
    return _filter(items, keyword=keyword, window_start=window_start, window_end=window_end, limit=limit)


def clean_html_text(value: str | None) -> str:
    if not value:
        return ""
    value = re.sub(r"<script[\s\S]*?</script>", " ", value, flags=re.I)
    value = re.sub(r"<style[\s\S]*?</style>", " ", value, flags=re.I)
    value = re.sub(r"<[^>]+>", " ", value)
    value = unescape(value)
    return re.sub(r"\s+", " ", value).strip()


def same_site(url: str, base_url: str) -> bool:
    parsed = urlsplit(url)
    base = urlsplit(base_url)
    if parsed.scheme not in {"http", "https"}:
        return False
    if not parsed.netloc:
        return True
    host = parsed.netloc.lower().removeprefix("www.")
    base_host = base.netloc.lower().removeprefix("www.")
    return host == base_host or host.endswith("." + base_host)


def site_rule_for_source(source: dict | None) -> dict:
    if not source:
        return {}
    return WEB_MONITOR_SITE_RULES.get(source.get("id") or "", {})


def normalize_monitor_title(title: str, source: dict | None = None) -> str:
    title = clean_html_text(title)
    source_name = (source or {}).get("name") or ""
    if source_name and title.endswith(f" - {source_name}"):
        title = title[: -len(f" - {source_name}")].strip()
    if " | " in title:
        parts = [part.strip() for part in title.split(" | ") if part.strip()]
        if parts:
            title = parts[0]
    return title


def strip_category_prefix(value: str) -> str:
    value = value.strip(" -–—|·")
    changed = True
    while changed:
        changed = False
        for prefix in WEB_MONITOR_CATEGORY_PREFIXES:
            if value.lower().startswith(prefix.lower() + " "):
                value = value[len(prefix) :].strip(" -–—|·")
                changed = True
    return value


def title_from_monitor_text(text: str, source: dict | None = None) -> str:
    text = normalize_monitor_title(text, source)
    text = re.sub(r"\b(Read more|Learn more|See more)\b", " ", text, flags=re.I)
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return ""
    matches = list(WEB_MONITOR_DATE_RE.finditer(text))
    if matches:
        match = matches[-1]
        after = strip_category_prefix(text[match.end() :])
        before = strip_category_prefix(text[: match.start()])
        if len(after) >= 8:
            return after[:180].strip()
        if len(before) >= 8:
            return before[-180:].strip()
    return strip_category_prefix(text[:180])


def context_title_for_link(context_text: str, source: dict | None = None) -> str:
    text = normalize_monitor_title(context_text, source)
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return ""
    # Webflow-style cards often render as: Title Date Read more.
    pattern = re.compile(
        r"([A-Z0-9][^|]{8,180}?)\s+("
        + WEB_MONITOR_DATE_RE.pattern
        + r")\s+(?:Read more|Learn more|See more)?\s*$",
        flags=re.I,
    )
    match = pattern.search(text)
    if match:
        return strip_category_prefix(match.group(1))[:180].strip()
    return title_from_monitor_text(text, source)


def looks_like_content_url(url: str, title: str, source: dict | None = None) -> bool:
    parsed = urlsplit(url)
    path = parsed.path.lower()
    title_lower = title.lower()
    rule = site_rule_for_source(source)
    if any(hint in path for hint in WEB_MONITOR_SKIP_HINTS):
        return False
    if any(value.lower() in path for value in rule.get("skip_path_contains", ())):
        return False
    if title_lower.strip() in WEB_MONITOR_SKIP_TITLES:
        return False
    path_hints = tuple(rule.get("path_hints") or ())
    if not rule.get("strict_path"):
        path_hints = path_hints + WEB_MONITOR_PATH_HINTS
    if any(hint.lower() in path for hint in path_hints):
        return True
    if re.search(r"/20\d{2}[/-]\d{1,2}[/-]\d{1,2}", path):
        return True
    if rule.get("strict_path"):
        return False
    if re.search(r"\b(ai|llm|agent|model|openai|claude|qwen|deepseek|kimi|mcp)\b", title_lower):
        return True
    return False


def extract_page_title(html: str, source: dict | None = None) -> str:
    og = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)["\']', html, flags=re.I)
    if og:
        return normalize_monitor_title(og.group(1), source)
    title = re.search(r"<title[^>]*>([\s\S]*?)</title>", html, flags=re.I)
    if title:
        return normalize_monitor_title(title.group(1), source)
    h1 = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", html, flags=re.I)
    if h1:
        return normalize_monitor_title(h1.group(1), source)
    return ""


def extract_page_summary(html: str) -> str:
    meta = re.search(
        r'<meta[^>]+(?:name|property)=["\'](?:description|og:description)["\'][^>]+content=["\']([^"\']+)["\']',
        html,
        flags=re.I,
    )
    if meta:
        return clean_html_text(meta.group(1))[:500]
    paragraphs = re.findall(r"<p[^>]*>([\s\S]*?)</p>", html, flags=re.I)
    for paragraph in paragraphs:
        text = clean_html_text(paragraph)
        if len(text) >= 60:
            return text[:500]
    return ""


def extract_page_date(html: str, url: str | None = None) -> str | None:
    patterns = [
        r'<meta[^>]+property=["\']article:published_time["\'][^>]+content=["\']([^"\']+)["\']',
        r'<meta[^>]+name=["\']date["\'][^>]+content=["\']([^"\']+)["\']',
        r'<meta[^>]+name=["\']publish_date["\'][^>]+content=["\']([^"\']+)["\']',
        r'<time[^>]+datetime=["\']([^"\']+)["\']',
        r'"datePublished"\s*:\s*"([^"]+)"',
        r'"dateModified"\s*:\s*"([^"]+)"',
    ]
    for pattern in patterns:
        match = re.search(pattern, html, flags=re.I)
        if match:
            parsed = parse_date_candidate(match.group(1))
            if parsed:
                return parsed
    if url:
        match = re.search(r"/(20\d{2})[/-](\d{1,2})[/-](\d{1,2})(?:/|$)", url)
        if match:
            year, month, day = map(int, match.groups())
            return datetime(year, month, day, tzinfo=timezone.utc).isoformat()
    return None


def parse_date_candidate(value: str | None) -> str | None:
    if not value:
        return None
    value = clean_html_text(value)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except Exception:
        try:
            parsed = parsedate_to_datetime(value)
        except Exception:
            match = re.search(r"(20\d{2})[/-](\d{1,2})[/-](\d{1,2})", value)
            if match:
                year, month, day = map(int, match.groups())
                parsed = datetime(year, month, day, tzinfo=timezone.utc)
            else:
                month_match = re.search(
                    r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\s+(\d{1,2}),\s*(20\d{2})\b",
                    value,
                    flags=re.I,
                )
                if not month_match:
                    return None
                month_name, day, year = month_match.groups()
                months = {
                    "jan": 1,
                    "feb": 2,
                    "mar": 3,
                    "apr": 4,
                    "may": 5,
                    "jun": 6,
                    "jul": 7,
                    "aug": 8,
                    "sep": 9,
                    "sept": 9,
                    "oct": 10,
                    "nov": 11,
                    "dec": 12,
                }
                parsed = datetime(int(year), months[month_name[:4].lower() if month_name.lower().startswith("sept") else month_name[:3].lower()], int(day), tzinfo=timezone.utc)
            if not parsed:
                return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat()


def extract_candidate_links(html: str, base_url: str, limit: int, source: dict | None = None) -> list[dict]:
    links = []
    seen = set()
    for match in re.finditer(r'<a\s+[^>]*href=["\']([^"\']+)["\'][^>]*>([\s\S]*?)</a>', html, flags=re.I):
        href, label_html = match.groups()
        if href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        url = urljoin(base_url, href)
        url = url.split("#", 1)[0]
        if url.rstrip("/") == base_url.rstrip("/"):
            continue
        if url in seen or not same_site(url, base_url):
            continue
        context_html = html[max(0, match.start() - 1200) : min(len(html), match.end() + 400)]
        context_text = clean_html_text(context_html)
        label_text = normalize_monitor_title(label_html, source)
        title = title_from_monitor_text(label_text, source)
        if title.lower() in {"read more", "learn more", "see more"} or len(title) < 8:
            title = context_title_for_link(context_text, source) or label_text
        if len(title) < 4:
            continue
        if not looks_like_content_url(url, title, source):
            continue
        published_at = parse_date_candidate(label_text) or parse_date_candidate(context_text)
        seen.add(url)
        links.append({"url": url, "title": title, "published_at": published_at})
        if len(links) >= limit:
            break
    return links


def default_web_monitor_state_dir(config: dict) -> Path | None:
    if config.get("web_monitor_state_dir"):
        return Path(config["web_monitor_state_dir"]).expanduser()
    registry_path = config.get("registry_path")
    if not registry_path:
        return None
    return Path(registry_path).expanduser().resolve().parent.parent / "data/web_monitor_state"


def state_file_for_source(state_dir: Path | None, source_id: str | None) -> Path | None:
    if not state_dir or not source_id:
        return None
    safe_id = re.sub(r"[^a-zA-Z0-9_.-]+", "_", source_id)
    return state_dir / f"{safe_id}.json"


def load_seen_urls(state_dir: Path | None, source_id: str | None) -> set[str]:
    path = state_file_for_source(state_dir, source_id)
    if not path or not path.exists():
        return set()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return set()
    return set(data.get("seen_urls") or [])


def save_seen_urls(state_dir: Path | None, source_id: str | None, seen_urls: set[str]) -> None:
    path = state_file_for_source(state_dir, source_id)
    if not path:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "source_id": source_id,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "seen_urls": sorted(seen_urls),
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def fetch_web_monitor_source(
    source: dict,
    per_source_limit: int,
    keyword: str | None,
    window_start,
    window_end,
    state_dir: Path | None = None,
    deep: bool = False,
    allow_undated: bool = False,
) -> list[dict]:
    urls = source.get("urls") or []
    if isinstance(urls, str):
        urls = [urls]
    source_name = source.get("name") or source.get("id") or "Web Monitor"
    source_id = source.get("id")
    source_rule = site_rule_for_source(source)
    effective_deep = bool(deep or source_rule.get("deep"))
    seen_urls = load_seen_urls(state_dir, source_id)
    current_seen = set(seen_urls)
    items = []
    for base_url in urls:
        try:
            html = _fetch_text_limited(base_url, timeout=8, max_bytes=int(source_rule.get("list_max_bytes") or 260_000))
        except Exception as exc:
            _ = exc
            continue
        candidate_multiplier = int(source_rule.get("candidate_multiplier") or 3)
        candidate_limit = per_source_limit * candidate_multiplier
        candidates = extract_candidate_links(html, base_url, candidate_limit, source)
        if not candidates:
            page_title = extract_page_title(html, source) or source_name
            page_date = extract_page_date(html, base_url)
            candidates = [{"url": base_url, "title": page_title, "published_at": page_date, "summary": extract_page_summary(html)}]
        for candidate in candidates:
            if len(items) >= per_source_limit:
                break
            candidate_url = candidate["url"]
            if candidate_url in seen_urls:
                continue
            page_html = ""
            if effective_deep:
                try:
                    page_html = _fetch_text_limited(candidate_url, timeout=5)
                except Exception:
                    pass
            title = extract_page_title(page_html, source) if page_html else ""
            summary = extract_page_summary(page_html) if page_html else ""
            published_at = (extract_page_date(page_html, candidate_url) if page_html else None) or candidate.get("published_at")
            title = title or candidate.get("title") or source_name
            summary = summary or candidate.get("summary") or f"Web monitor discovered a new page from {source_name}."
            published_at = published_at or parse_date_candidate(title)
            if not published_at and not allow_undated:
                continue
            published_at = published_at or window_end.astimezone(timezone.utc).isoformat()
            item = {
                "source": source_name,
                "source_name": source_name,
                "title": title,
                "url": candidate_url,
                "summary": summary,
                "published_at": published_at,
                "discovered_at": window_end.astimezone(timezone.utc).isoformat(),
                "published_at_source": "page_or_discovered_at",
                "content": summary,
                "fetch_status": "ok",
                "source_type": source.get("type") or "web_monitor",
                "platform": source.get("platform") or "web",
                "category": "web-monitor",
                "source_tags": source.get("tags") or [],
                "entity_tags": [value for value in [source.get("company_id")] if value],
                "source_priority": source.get("priority"),
                "source_reliability": source.get("reliability"),
                "is_official_source": int(source.get("type") == "official_blog"),
                "is_primary_source": int(source.get("type") in {"official_blog", "blog", "changelog", "github"}),
                "registry_source_id": source.get("id"),
                "registry_migration_status": source.get("migration_status"),
                "registry_source_group": source.get("source_group"),
                "registry_coverage_role": source.get("coverage_role"),
                "registry_fetch_method": source.get("fetch_method"),
                "registry_fallback_method": source.get("fallback_method"),
                "registry_cost_level": source.get("cost_level"),
                "registry_expected_frequency": source.get("expected_frequency"),
                "registry_criticality": source.get("criticality"),
            }
            if keyword and not _filter([item], keyword, window_start, window_end, 1):
                continue
            if item.get("published_at") and not _within_window(item, window_start, window_end):
                continue
            items.append(item)
            current_seen.add(candidate_url)
        time.sleep(0.1)
    save_seen_urls(state_dir, source_id, current_seen)
    return items[:per_source_limit]


def load_source_registry(path: str | None) -> dict:
    if not path:
        return {"sources": []}
    registry_path = Path(path)
    if not registry_path.exists():
        return {"sources": []}
    text = registry_path.read_text(encoding="utf-8")
    if registry_path.suffix.lower() in {".yaml", ".yml"}:
        if yaml is None:
            return parse_source_registry_yaml_subset(text)
        return yaml.safe_load(text) or {"sources": []}
    return json.loads(text)


def parse_source_registry_yaml_subset(text: str) -> dict:
    sources = []
    external_curated_sources = []
    section = None
    current = None
    current_list_key = None

    for raw_line in text.splitlines():
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        line = raw_line.strip()
        if indent == 0 and line.endswith(":"):
            if current is not None and section in {"sources", "external_curated_sources"}:
                (sources if section == "sources" else external_curated_sources).append(current)
            section = line[:-1]
            current = None
            current_list_key = None
            continue
        if section not in {"sources", "external_curated_sources"}:
            continue
        if line.startswith("- "):
            value = line[2:].strip()
            if current is not None and current_list_key and indent > 2:
                current.setdefault(current_list_key, []).append(parse_scalar(value))
                continue
            if current is not None:
                (sources if section == "sources" else external_curated_sources).append(current)
            current = {}
            current_list_key = None
            if value and ":" in value:
                key, value = value.split(":", 1)
                current[key.strip()] = parse_scalar(value)
            continue
        if current is not None and ":" in line:
            key, value = line.split(":", 1)
            key = key.strip()
            value = value.strip()
            if value == "":
                current[key] = []
                current_list_key = key
            else:
                current[key] = parse_scalar(value)
                current_list_key = None

    if current is not None and section in {"sources", "external_curated_sources"}:
        (sources if section == "sources" else external_curated_sources).append(current)
    return {"sources": sources, "external_curated_sources": external_curated_sources}


def parse_scalar(value: str):
    value = value.strip()
    if value in {"null", "Null", "NULL", ""}:
        return None
    if value in {"true", "True", "TRUE"}:
        return True
    if value in {"false", "False", "FALSE"}:
        return False
    try:
        return int(value)
    except ValueError:
        pass
    try:
        return float(value)
    except ValueError:
        pass
    if (value.startswith('"') and value.endswith('"')) or (value.startswith("'") and value.endswith("'")):
        return value[1:-1]
    return value


def fetch_registry_sources(config: dict, keyword: str | None, window_start, window_end) -> list[dict]:
    registry = load_source_registry(config.get("registry_path"))
    keyword = keyword or config.get("registry_keyword")
    statuses = set(config.get("registry_statuses") or ["owned", "verify"])
    per_source_limit = int(config.get("registry_per_source_limit") or 5)
    total_limit = int(config.get("registry_total_limit") or config.get("limit", 30))
    web_monitor_state_dir = default_web_monitor_state_dir(config)
    web_monitor_deep = bool(config.get("registry_web_monitor_deep", False))
    web_monitor_allow_undated = bool(config.get("registry_web_monitor_allow_undated", False))
    items = []
    for source in registry.get("sources", []):
        if not source.get("enabled", True):
            continue
        if source.get("migration_status") not in statuses:
            continue
        rss = source.get("rss")
        fetch_method = source.get("fetch_method")
        if rss:
            source_items = fetch_rss(rss, source.get("name") or source.get("id"), per_source_limit, keyword, window_start, window_end)
            source_items = [item for item in source_items if item.get("published_at")]
        elif fetch_method in {"web_monitor", "github_or_web_monitor"}:
            source_items = fetch_web_monitor_source(
                source,
                per_source_limit,
                keyword,
                window_start,
                window_end,
                state_dir=web_monitor_state_dir,
                deep=web_monitor_deep,
                allow_undated=web_monitor_allow_undated,
            )
            source_items = [item for item in source_items if item.get("published_at")]
        else:
            continue
        for item in source_items:
            item.update(
                {
                    "source": source.get("name") or item.get("source"),
                    "source_name": source.get("name") or item.get("source_name"),
                    "source_type": source.get("type") or item.get("source_type") or "rss",
                    "platform": source.get("platform") or item.get("platform") or "web",
                    "category": item.get("category") or "registry-source",
                    "source_tags": source.get("tags") or [],
                    "entity_tags": [value for value in [source.get("company_id")] if value],
                    "source_priority": source.get("priority"),
                    "source_reliability": source.get("reliability"),
                    "is_official_source": int(source.get("type") == "official_blog"),
                    "is_primary_source": int(source.get("type") in {"official_blog", "blog", "changelog"}),
                    "registry_source_id": source.get("id"),
                    "registry_migration_status": source.get("migration_status"),
                    "registry_source_group": source.get("source_group"),
                    "registry_coverage_role": source.get("coverage_role"),
                    "registry_fetch_method": source.get("fetch_method"),
                    "registry_fallback_method": source.get("fallback_method"),
                    "registry_cost_level": source.get("cost_level"),
                    "registry_expected_frequency": source.get("expected_frequency"),
                    "registry_criticality": source.get("criticality"),
                }
            )
        items.extend(source_items)
        if len(items) >= total_limit:
            break
        time.sleep(float(config.get("registry_request_interval_seconds", 0.1)))
    return items[:total_limit]


def fetch_ai_newsletters(limit: int, keyword: str | None, window_start, window_end) -> list[dict]:
    items = []
    for name, url in AI_NEWSLETTER_SOURCES:
        items.extend(fetch_rss(url, name, max(2, limit // 3), keyword, window_start, window_end))
        time.sleep(0.1)
    return items[:limit]


def find_opml(config: dict) -> Path | None:
    paths = []
    if config.get("opml_path"):
        paths.append(Path(config["opml_path"]))
    paths.append(Path.home() / ".config/news-aggregator/user_sources.opml")
    for path in paths:
        if path.exists():
            return path
    return None


def fetch_user(limit: int, keyword: str | None, window_start, window_end, config: dict) -> list[dict]:
    opml = find_opml(config)
    if not opml:
        return []
    try:
        root = ET.fromstring(opml.read_text(encoding="utf-8"))
    except Exception:
        return []
    feeds = []
    for node in root.iter("outline"):
        url = node.attrib.get("xmlUrl")
        if url:
            feeds.append((node.attrib.get("title") or node.attrib.get("text") or "User Feed", url))
    items = []
    for name, url in feeds:
        items.extend(fetch_rss(url, name, 3, keyword, window_start, window_end))
        if len(items) >= limit:
            break
    return items[:limit]


def fetch(config: dict, window_start, window_end) -> list[dict]:
    requested = config.get("sources") or ["github", "hackernews", "ai_newsletters"]
    limit = int(config.get("limit", 15))
    keyword = config.get("keyword")
    all_items = []
    for source in requested:
        if source == "hackernews":
            all_items.extend(fetch_hackernews(limit, keyword, window_start, window_end))
        elif source == "github":
            all_items.extend(fetch_github(limit, keyword, window_start, window_end))
        elif source == "arxiv":
            all_items.extend(fetch_arxiv(limit, keyword, window_start, window_end))
        elif source == "ai_newsletters":
            all_items.extend(fetch_ai_newsletters(limit, keyword, window_start, window_end))
        elif source == "aihot":
            all_items.extend(fetch_rss("https://aihot.virxact.com/rss", "AIHOT", limit, keyword, window_start, window_end))
        elif source == "source_registry":
            all_items.extend(fetch_registry_sources(config, keyword, window_start, window_end))
        elif source == "user":
            all_items.extend(fetch_user(limit, keyword, window_start, window_end, config))
    return all_items
