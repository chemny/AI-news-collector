# Source Registry Schema

`source_registry.yaml` is the local source-of-truth for owned and externally curated information sources. Treat it as an information-source asset registry, not only as a crawler config.

Default project path:

```text
config/source_registry.yaml
```

## Purpose

Use the registry to move from third-party curated feeds toward controllable local collection.

Source roles:

- `owned`: collected directly by our adapters.
- `verify`: candidate source that looks collectable but needs endpoint validation.
- `external_only`: source should stay behind an external service for now.
- `ignore`: low-value or irrelevant source.

Target source mix:

- first-party owned sources: 70%
- social radar sources: 20%
- external curated supplements: 10%

Collection tiers:

- `stable_direct`: RSS/API/GitHub/arXiv or another stable public endpoint.
- `web_monitor`: whitelisted public pages monitored without login, proxying, or anti-bot bypass.
- `fallback_aihot`: mainly covered by AIHOT until a direct path is verified.
- `manual_review`: valuable source, but not collected automatically in V1.

## Top-Level Fields

| Field | Meaning |
|---|---|
| `version` | Schema version. Current value is `2`. |
| `policy` | Local collection policy and default behavior. |
| `sources` | Directly collectable or candidate sources. |
| `external_curated_sources` | External APIs or curated services such as AIHOT. |

## Source Fields

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | Stable lowercase identifier. |
| `name` | yes | Human-readable source name. |
| `type` | yes | `official_blog`, `rss`, `blog`, `newsletter`, `changelog`, `x`, `github`, `paper`, `media`, `external_api`. |
| `platform` | yes | `web`, `rss`, `x`, `github`, `other`. |
| `company_id` | no | Optional link to `builder_source_profiles.yaml`. |
| `source_group` | yes | Portfolio group, e.g. `frontier_ai_company`, `china_ai_company`, `media`, `independent_builder`. |
| `coverage_role` | yes | Why this source exists: `official_truth`, `early_signal`, `media_signal`, `expert_signal`, `research_signal`, `supplement_and_discovery`. |
| `urls` | no | Canonical web URLs. |
| `rss` | no | RSS/Atom feed URL when available. |
| `x_handle` | no | X handle for source accounts. |
| `fetch_method` | yes | Collection path: `rss`, `web_monitor`, `github_or_web_monitor`, `x_api`, `x_rss`, `public_api`, `manual_review`. |
| `fallback_method` | yes | Backup path when direct collection fails: `aihot`, `rsshub`, `manual_review`, `none`. |
| `collection_tier` | yes | Operational tier: `stable_direct`, `web_monitor`, `fallback_aihot`, or `manual_review`. |
| `cost_level` | yes | `free`, `paid_optional`, `paid_required`, or `unknown`. |
| `expected_frequency` | no | Expected update cadence: `daily`, `weekly`, `monthly`, `irregular`. |
| `criticality` | no | `high`, `medium`, or `low` for coverage reporting. |
| `priority` | yes | Local editorial priority. |
| `reliability` | yes | Baseline source reliability. |
| `enabled` | yes | Whether the source should be collected. |
| `migration_status` | yes | `owned`, `verify`, `external_only`, or `ignore`. |
| `tags` | no | Editorial tags used as source hints. |

## Coverage Reporting

Run:

```bash
python3 scripts/source_coverage_report.py --registry config/source_registry.yaml --db data/media_sources.sqlite --date YYYY-MM-DD
```

Use the report to answer:

- Which first-party sources produced items today?
- Which high-priority sources are not directly collectable yet?
- Which stories were only discovered through AIHOT?
- Which registry sources have no RSS/API route and need web monitoring, RSSHub, paid API, or manual review?

## AIHOT Migration Rule

AIHOT should be treated as `external_curated_signal`, not as the core collector.

Use AIHOT to:

- discover candidate sources,
- cross-check our owned sources,
- catch missed stories,
- provide Chinese curated fallback.

Do not depend on AIHOT as the only source for critical categories.
