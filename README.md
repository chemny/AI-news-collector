# AI news collector

English | [中文](README.zh.md)

Local-first media source collection skill for AI news, creator workflows, daily briefings, deduplication, and topic candidate generation.

Designed to be portable across Codex, Claude Code, and OpenClaw. The repository root is the skill root; `SKILL.md` lives at the top level.

## Preview

![AI briefing preview](assets/ai-briefing-preview.png)

## What It Does

AI news collector turns public feeds, external curated signals, and X builder timelines into a local SQLite source pool.

It is designed for creators, researchers, and editorial teams that need a repeatable AI news briefing workflow without sending their source library to a hosted database.

## Core Capabilities

| Capability | What it helps you do |
|---|---|
| Rolling-window collection | Build briefings for the latest 6, 12, or 24 hours with the same boundary applied to collection and curation. |
| Quality and source ranking | Prioritize technical substance and first-hand sources over raw social repetition. |
| Auditable deduplication | Keep duplicate evidence while selecting one stronger primary item for display. |
| Tiered briefing | Separate core stories, worthwhile updates, and quick reads without exceeding the configured maximum. |
| Quality gate | Stop incomplete reports with English-only selected items or missing output files. |

It supports:

- strict past-24-hour collection
- raw payload preservation
- normalized content cards
- same-day and recent-day deduplication
- quality-based primary item selection
- reference source tracking
- AI daily briefing output
- topic candidate generation for creator workflows
- source asset coverage reporting

## Architecture

The SQLite database is organized as a pipeline:

| Layer | Table | Purpose |
|---|---|---|
| Raw capture | `raw_source_records` | Store external data exactly as captured. |
| Normalized cards | `source_items` | Clean and structure content for downstream use. |
| Deduplication | `item_duplicates` | Record duplicate relationships and evidence. |
| Display cards | `event_clusters` | Keep one primary item and attach duplicate/similar sources as references. |
| Topic pool | `topic_candidates` | Convert information into creator-ready topic ideas. |
| Run audit | `collection_runs` | Track run windows, counts, errors, config hash, and processing versions. |
| Source config | `sources` | Snapshot configured sources. |
| Builder stats | `builder_activity_stats` | Track X builder account posting volume and collection health. |

See [`references/sqlite-schema.md`](references/sqlite-schema.md) for field-level details.

## Installation

Send this to your Agent:

```text
Install this Skill for me:
https://github.com/chemny/AI-news-collector
```

The Agent will choose the installation method for the current client, check dependencies, and verify that the Skill loads.

## Requirements

Python 3.11+ is recommended. Optional Python packages are declared in `requirements.txt`.

## Quick Start

From the repository root:

```bash
python3 scripts/workflow.py --config examples/sources.yaml --mode full
```

For an ad-hoc rolling window, use `--hours` so collection and curation share
the same boundary, for example:

```bash
python3 scripts/workflow.py --config config/sources.yaml --mode full --hours 6
```

`full` mode ends with a quality gate. The run succeeds only when coverage
limitations are disclosed, selected briefing items have Chinese titles and
summaries, and both Markdown and HTML outputs exist and are non-empty. Partial
account or feed failures preserve usable results while marking the source as
`partial` or `failed`.

Collection reports separate records newly inserted by the current run from the
current daily-bucket totals, so an idempotent retry is not misread as a small
collection.

This runs:

1. collection
2. normalization
3. deduplication
4. curation
5. briefing generation and validation

## Usage Examples

```text
Collect the latest 6 hours of AI news and generate a Chinese briefing.
```

```text
Refresh today's source pool, deduplicate it, and show me the highest-value technical stories.
```

## How It Works

The workflow collects public sources into SQLite, normalizes and filters records, resolves same-day and recent duplicates, builds ranked event clusters, renders a tiered briefing, and validates the final Chinese output before reporting success.

Outputs are written under `data/` by default when using `config/sources.yaml`.

Useful commands:

```bash
python3 scripts/collect.py --config config/sources.yaml --mode daily
python3 scripts/curate.py --config config/sources.yaml
python3 scripts/briefing.py --config config/sources.yaml
python3 scripts/source_coverage_report.py --registry config/source_registry.yaml --db data/media_sources.sqlite
python3 scripts/raw_data_quality_report.py --db data/media_sources.sqlite
python3 scripts/report_builder_activity.py --db data/media_sources.sqlite --days 7
```

## Configuration

Use [`config/sources.yaml`](config/sources.yaml) for the local runtime. Use
[`examples/sources.yaml`](examples/sources.yaml) only as a portable template.

The local runtime config points at the skill-owned data directory:

```yaml
project:
  data_dir: data
  database_path: data/media_sources.sqlite
```

Recommended source roles:

| Source | Role |
|---|---|
| `aihot_selected` | External curated signal. Useful for discovery and coverage checks. |
| `news_aggregator` | Local owned/candidate web and RSS source collector. |
| `x_builders` | X builder monitoring through public RSS/Nitter-style endpoints. |

AIHOT is an external curated signal, not the local source of truth. For controllability, migrate stable sources into `config/source_registry.yaml` or your own project registry.

`source_registry.yaml` is intended to be an information-source asset registry. Use it to track first-party sources, social radar sources, media feeds, fetch methods, fallbacks, cost level, and coverage gaps.

## Platform Compatibility

Static compatibility review:

- Codex: supported by standard root-level `SKILL.md`.
- Claude Code: expected to work as a root-level skill directory.
- OpenClaw: expected to work as a self-contained skill directory.

Only Codex-style local execution has been exercised in this repository preparation. Claude Code and OpenClaw should be verified in their own runtimes before claiming tested support.

## Repository Structure

```text
SKILL.md          Skill instructions and workflow contract
config/           Runtime source, profile, scoring, and briefing configuration
scripts/          Collection, normalization, curation, briefing, and validation tools
references/       Storage, adapter, quality, and deduplication contracts
tests/            Regression tests for deduplication and briefing quality
assets/           Public documentation screenshots
data/             Local generated data, ignored by Git
```

## Attribution

This skill includes integration ideas and public-source notes inspired by:

- AIHOT-related interfaces, ideas, and selected content references from [KKKKhazix/khazix-skills](https://github.com/KKKKhazix/khazix-skills)
- follow-builders
- news aggregator style feed collection

See `vendor/*/source-notes.md`. Users do not need to install those upstream skills separately.

## Limitations

- X collection depends on public RSS/Nitter-style endpoints and may be unstable.
- Some providers may omit per-item publish times; strict 24-hour filtering may skip those rows.
- Local title/summary generation is conservative and extractive by default.
- No API keys are required by the default example config.

## License

MIT.
