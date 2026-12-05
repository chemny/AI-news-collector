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

Python 3.11+ is required. Runtime packages are declared in `requirements.txt`:

- `PyYAML` for configuration loading
- `tzdata` for reliable IANA timezone support, especially on Windows

The installing Agent should install these packages and run the environment
diagnostic before the first collection.

## Quick Start

From the repository root:

```bash
python3 scripts/doctor.py
python3 scripts/workflow.py --config examples/sources.yaml --mode full
```

The example configuration disables the less reliable X/Nitter adapter, making
it the recommended first-success path. After that succeeds, use the full
runtime configuration:

```bash
python3 scripts/workflow.py --config config/sources.yaml --mode full
```

Windows PowerShell:

```powershell
py -3 scripts\doctor.py
py -3 scripts\workflow.py --config examples\sources.yaml --mode full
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

## Verification

After installation, send this to your Agent:

```text
Run the AI-news-collector environment diagnostic, then use the example
configuration to generate a 24-hour AI briefing. Confirm that the Markdown and
HTML files exist and report any partial or failed sources.
```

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

Runtime paths are resolved relative to the Skill root, not the Agent's current
working directory. Required output folders are created automatically on first
run:

```yaml
project:
  data_dir: data
  database_path: data/media_sources.sqlite
```

Local runtime output such as `data/`, SQLite databases, `__pycache__/`, and
`.DS_Store` is ignored and should not be committed.

Recommended source roles:

| Source | Role |
|---|---|
| `aihot_selected` | External curated signal. Off by default: `aihot_all` already carries the pick flag and score. |
| `news_aggregator` | Local owned/candidate web and RSS source collector. |
| `x_builders` | X builder monitoring through public RSS/Nitter-style endpoints. |

AIHOT is an external curated signal, not the local source of truth. For controllability, migrate stable sources into `config/source_registry.yaml` or your own project registry.

`source_registry.yaml` is intended to be an information-source asset registry. Use it to track first-party sources, social radar sources, media feeds, fetch methods, fallbacks, cost level, and coverage gaps.

## Platform Compatibility

Static compatibility review:

- Codex: tested on macOS with a clean repository copy.
- Claude Code: structurally compatible, not runtime-tested.
- OpenClaw: structurally compatible, not runtime-tested.
- macOS: tested.
- Linux: statically reviewed, not runtime-tested.
- Windows: statically reviewed with relative paths, `py -3` commands, automatic
  directory creation, and `tzdata`; not runtime-tested.

Do not interpret structural compatibility as a claim of full runtime testing.

## Repository Structure

```text
SKILL.md          Skill instructions and workflow contract
config/           Runtime source, profile, scoring, and briefing configuration
scripts/          Collection, diagnostics, normalization, curation, briefing, and validation tools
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
