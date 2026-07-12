# Adapter Contract

Adapters fetch data from third-party sources. They should be simple, deterministic, and safe.

## Interface

Every adapter module should expose:

```python
def fetch(config: dict, window_start: datetime, window_end: datetime) -> list[dict]:
    ...
```

Return a list of dictionaries. Each dictionary can be either:

- already close to source-card fields, or
- raw payload with enough fields for `normalize.py`.

Adapters should not write directly to final SQLite tables.

Adapters that collect multiple independent units (accounts, feeds, or registry
entries) must expose run diagnostics through `LAST_FETCH_DIAGNOSTICS` with
`attempted`, `succeeded`, `failed`, and bounded `failures` details. A partial
unit failure must not abort usable results, but the collector must surface the
source as `partial`; if all attempted units fail, surface it as `failed`.
Failure details must avoid credentials and should be capped by the adapter when
the unit count is large.

## Required Raw Fields

Adapters should try to provide:

- `title`
- `url`
- `source_name`
- `published_at`
- `summary` or `content`
- `author`
- `category`
- `tags`
- `heat`

Missing optional fields are acceptable. Missing `title` or `url` usually means the item should be skipped.

## Current Adapters

### follow_builders

Reads public GitHub raw feed files:

- `feed-x.json`
- `feed-podcasts.json`
- `feed-blogs.json`

No user API key is needed when reading the central feed.

### x_builder_monitor

Reads builder X timelines through Nitter RSS using a local builder profile list.

Required config:

- `profiles_path`: YAML or JSON file with `builders`.
- `nitter_instances`: list of Nitter base URLs, such as `https://nitter.net`.

The adapter should provide:

- `author`
- `author_handle`
- `published_at`
- `url`
- `summary` / `content`
- `is_repost`
- `original_handle` when the item is a repost

This adapter is the preferred V1 path for X builder content. It does not provide stable engagement metrics.

### aihot

Calls `https://aihot.virxact.com/api/public/*`.

Always send a browser User-Agent header.

Default collection should use selected items with a 24-hour `since` window.

### news_aggregator

Self-contained V1 collector inspired by `news-aggregator-skill`.

V1 enables a small stable public source set:

- `github`
- `hackernews`
- `ai_newsletters`
- `arxiv`
- `aihot`
- `user`
- `source_registry`

Avoid fragile private-cookie sources in V1. Do not require users to install the upstream `news-aggregator-skill`.

When `source_registry` is enabled, sources with RSS are collected through RSS.
Sources whose `fetch_method` is `web_monitor` or `github_or_web_monitor` are
handled as whitelist source monitors:

- fetch only the configured public URLs,
- extract likely content links from the page,
- keep a local seen-URL snapshot under `web_monitor_state_dir`,
- emit only newly discovered URLs,
- do not log in, bypass anti-bot systems, use proxies, or crawl arbitrary sites.

`registry_web_monitor_deep: false` is the default. In this mode the adapter does
not fetch every discovered detail page; it uses the listing-page link text and
URL, making the monitor faster and less fragile. Enable deep mode only for
high-value sources that need detail-page title/date extraction.
