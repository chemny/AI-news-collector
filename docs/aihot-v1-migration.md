# AIHOT v1 local adapter validation (2026-11-16)

The runtime adapter uses https://aihot.news/api/v1.

2026-12-05: requests must not identify as `aihot-skill/0.3.0`. AIHOT retired that
client on 2026-11-30 and answers every request from it with HTTP 410
`skill_retired`. The adapter now sends `User-Agent: AI-news-collector/<version>`.
AIHOT allows at most 150 requests per IP per hour across API, feeds and articles.

- Items: cursor pagination, repeated/missing cursor detection, duplicate IDs suppressed.
- A configurable `max_pages` (default 100) bounds requests; reaching it with more
  data raises an explicit incomplete-collection error rather than returning a
  silently truncated success. Distinct cursor requests are paced at 1.1 seconds.
- Rolling window selection uses the requested start relative to current UTC time,
  not merely the requested interval duration. Starts older than 7 days fail clearly.
  A one-minute margin avoids using 24h at its moving lower edge. The collector
  still applies exact requested boundaries. This API cannot provide arbitrary
  historical item backfills; daily reports are a separate data product.
- Daily reads `report.sections` and `report.flashes`; attribution and original
  title/link fields are retained and flattened for existing normalization.
- HTTP transport requests gzip and verifies TLS certificates; certificate failures
  are no longer retried with verification disabled. HTTP errors propagate.
- No polling schedule or paid service was added. Each response's ETag is cached
  under `data/aihot_http_cache/` (override with `AIHOT_HTTP_CACHE_DIR`); the next
  request sends `If-None-Match`, and a 304 reuses the cached page.
- Responses must carry `schemaVersion: 1`; any other version fails the source
  instead of being parsed silently.
- `aihot_all` already returns picks with `selected` and a 0-100 `score`; both feed
  `platform_engagement_percentile` (score/100, +0.1 for picks) and the tag
  `AIHOT 精选`, so `aihot_selected` is disabled by default to avoid a duplicate fetch.
- Anonymous read-only access does not grant public/commercial redistribution rights.
  Check provider authorization before integrating this source into a public product.

Official documentation: https://aihot.news/agent?tab=api#legacy-api-migration
Schema: https://aihot.news/openapi-v1.json

Tests: `python3 -B -m unittest discover -s tests -v`
