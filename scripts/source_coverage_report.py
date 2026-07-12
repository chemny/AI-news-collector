#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sqlite3
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None


def load_registry(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise SystemExit(f"Registry not found: {path}")
    text = path.read_text(encoding="utf-8")
    if yaml is None:
        raise SystemExit("PyYAML is required for source coverage reports. Install with: pip install PyYAML")
    return yaml.safe_load(text) or {}


def connect(path: Path) -> sqlite3.Connection:
    if not path.exists():
        raise SystemExit(f"Database not found: {path}")
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def latest_bucket(conn: sqlite3.Connection) -> str:
    row = conn.execute("SELECT max(daily_bucket) AS bucket FROM source_items").fetchone()
    if not row or not row["bucket"]:
        raise SystemExit("No source_items rows found.")
    return row["bucket"]


def registry_items(registry: dict[str, Any]) -> list[dict[str, Any]]:
    return [dict(item) for item in registry.get("sources", [])]


def source_item_rows(conn: sqlite3.Connection, daily_bucket: str) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT
          si.item_uid,
          si.source_name,
          si.raw_source,
          si.status,
          si.title,
          si.title_zh,
          si.url,
          si.published_at,
          si.collector_rank_score,
          rr.raw_payload_json
        FROM source_items si
        LEFT JOIN raw_source_records rr ON rr.raw_uid = si.raw_record_uid
        WHERE si.daily_bucket = ?
        """,
        (daily_bucket,),
    ).fetchall()


def payload(row: sqlite3.Row) -> dict[str, Any]:
    raw = row["raw_payload_json"]
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


def summarize_registry(registry_sources: list[dict[str, Any]]) -> dict[str, Counter]:
    return {
        "by_group": Counter(src.get("source_group") or "unknown" for src in registry_sources),
        "by_status": Counter(src.get("migration_status") or "unknown" for src in registry_sources),
        "by_collection_tier": Counter(src.get("collection_tier") or infer_collection_tier(src) for src in registry_sources),
        "by_fetch_method": Counter(src.get("fetch_method") or "unknown" for src in registry_sources),
        "by_cost": Counter(src.get("cost_level") or "unknown" for src in registry_sources),
    }


def infer_collection_tier(src: dict[str, Any]) -> str:
    fetch_method = src.get("fetch_method")
    fallback_method = src.get("fallback_method")
    if fetch_method in {"rss", "public_api", "x_api", "x_rss"} or src.get("rss"):
        return "stable_direct"
    if fetch_method in {"web_monitor", "github_or_web_monitor"}:
        return "web_monitor"
    if fallback_method == "aihot":
        return "fallback_aihot"
    if fetch_method == "manual_review":
        return "manual_review"
    return "unknown"


def build_coverage(registry_sources: list[dict[str, Any]], rows: list[sqlite3.Row]) -> dict[str, Any]:
    by_registry_id: dict[str, list[sqlite3.Row]] = defaultdict(list)
    aihot_source_names = Counter()
    connector_source_names = Counter()
    for row in rows:
        data = payload(row)
        registry_id = data.get("registry_source_id")
        if registry_id:
            by_registry_id[registry_id].append(row)
        if row["raw_source"] == "aihot":
            aihot_source_names[row["source_name"] or "unknown"] += 1
        connector_source_names[row["source_name"] or "unknown"] += 1

    covered = []
    gaps = []
    web_monitor_gaps = []
    fallback_only = []
    manual_review = []
    disabled = []
    for src in registry_sources:
        source_id = src.get("id")
        rows_for_source = by_registry_id.get(source_id, [])
        collection_tier = src.get("collection_tier") or infer_collection_tier(src)
        new_count = sum(1 for row in rows_for_source if row["status"] == "new")
        total_count = len(rows_for_source)
        record = {
            "id": source_id,
            "name": src.get("name"),
            "source_group": src.get("source_group"),
            "coverage_role": src.get("coverage_role"),
            "migration_status": src.get("migration_status"),
            "fetch_method": src.get("fetch_method"),
            "fallback_method": src.get("fallback_method"),
            "collection_tier": collection_tier,
            "criticality": src.get("criticality"),
            "priority": src.get("priority") or 0,
            "reliability": src.get("reliability") or 0,
            "rss": src.get("rss"),
            "enabled": src.get("enabled", True),
            "new_count": new_count,
            "total_count": total_count,
        }
        if total_count:
            covered.append(record)
        elif not src.get("enabled", True):
            disabled.append(record)
        elif src.get("migration_status") in {"owned", "verify"}:
            if collection_tier == "web_monitor":
                web_monitor_gaps.append(record)
            elif collection_tier == "fallback_aihot":
                fallback_only.append(record)
            elif collection_tier == "manual_review":
                manual_review.append(record)
            elif src.get("rss") or src.get("fetch_method") in {"public_api", "x_api", "x_rss", "rss"}:
                gaps.append(record)
            elif src.get("fallback_method") == "aihot":
                fallback_only.append(record)
            else:
                manual_review.append(record)

    return {
        "covered": covered,
        "gaps": sorted(gaps, key=lambda x: (x["criticality"] != "high", -float(x["priority"] or 0), x["name"] or "")),
        "web_monitor_gaps": sorted(web_monitor_gaps, key=lambda x: (x["criticality"] != "high", -float(x["priority"] or 0), x["name"] or "")),
        "fallback_only": sorted(fallback_only, key=lambda x: (x["criticality"] != "high", -float(x["priority"] or 0), x["name"] or "")),
        "manual_review": sorted(manual_review, key=lambda x: (x["criticality"] != "high", -float(x["priority"] or 0), x["name"] or "")),
        "disabled": sorted(disabled, key=lambda x: (x["criticality"] != "high", -float(x["priority"] or 0), x["name"] or "")),
        "aihot_source_names": aihot_source_names,
        "connector_source_names": connector_source_names,
    }


def table(headers: list[str], rows: list[list[Any]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        values = [str(value).replace("\n", " ").replace("|", "/") for value in row]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def counter_table(counter: Counter, headers: tuple[str, str]) -> str:
    return table(list(headers), [[name, count] for name, count in counter.most_common()])


def render_report(
    daily_bucket: str,
    registry: dict[str, Any],
    registry_sources: list[dict[str, Any]],
    rows: list[sqlite3.Row],
    coverage: dict[str, Any],
) -> str:
    summary = summarize_registry(registry_sources)
    new_rows = [row for row in rows if row["status"] == "new"]
    lines = [
        f"# Source Coverage Report · {daily_bucket}",
        "",
        "## Summary",
        "",
        f"- Registry version: `{registry.get('version')}`",
        f"- Registry sources: `{len(registry_sources)}`",
        f"- Collected source_items: `{len(rows)}`",
        f"- Final new items: `{len(new_rows)}`",
        f"- Registry sources with direct output: `{len(coverage['covered'])}`",
        f"- Stable direct sources without bucket output: `{len(coverage['gaps'])}`",
        f"- Web monitor sources without bucket output: `{len(coverage['web_monitor_gaps'])}`",
        f"- AIHOT fallback-only gaps: `{len(coverage['fallback_only'])}`",
        f"- Manual review gaps: `{len(coverage['manual_review'])}`",
        f"- Disabled registry sources: `{len(coverage['disabled'])}`",
        "",
        "## Registry Portfolio",
        "",
        "### By Source Group",
        "",
        counter_table(summary["by_group"], ("Source group", "Count")),
        "",
        "### By Migration Status",
        "",
        counter_table(summary["by_status"], ("Status", "Count")),
        "",
        "### By Collection Tier",
        "",
        counter_table(summary["by_collection_tier"], ("Collection tier", "Count")),
        "",
        "### By Fetch Method",
        "",
        counter_table(summary["by_fetch_method"], ("Fetch method", "Count")),
        "",
        "## Covered Registry Sources",
        "",
    ]
    lines.append(
        table(
            ["ID", "Name", "Tier", "Group", "Role", "New", "Total"],
            [
                [
                    item["id"],
                    item["name"],
                    item["collection_tier"],
                    item["source_group"],
                    item["coverage_role"],
                    item["new_count"],
                    item["total_count"],
                ]
                for item in sorted(coverage["covered"], key=lambda x: (-x["new_count"], x["name"] or ""))
            ],
        )
    )
    lines.extend(["", "## Stable Direct Sources Without Bucket Output", ""])
    lines.append(
        table(
            ["ID", "Name", "Criticality", "Method", "Fallback", "Priority"],
            [
                [item["id"], item["name"], item["criticality"], item["fetch_method"], item["fallback_method"], item["priority"]]
                for item in coverage["gaps"]
            ],
        )
    )
    lines.extend(["", "## Web Monitor Sources Without Bucket Output", ""])
    lines.append(
        table(
            ["ID", "Name", "Group", "Criticality", "Method", "Fallback"],
            [
                [item["id"], item["name"], item["source_group"], item["criticality"], item["fetch_method"], item["fallback_method"]]
                for item in coverage["web_monitor_gaps"]
            ],
        )
    )
    lines.extend(["", "## AIHOT Fallback-Only Gaps", ""])
    lines.append(
        table(
            ["ID", "Name", "Group", "Criticality", "Method", "Fallback"],
            [
                [item["id"], item["name"], item["source_group"], item["criticality"], item["fetch_method"], item["fallback_method"]]
                for item in coverage["fallback_only"]
            ],
        )
    )
    lines.extend(["", "## Manual Review Gaps", ""])
    lines.append(
        table(
            ["ID", "Name", "Group", "Criticality", "Method", "Fallback"],
            [
                [item["id"], item["name"], item["source_group"], item["criticality"], item["fetch_method"], item["fallback_method"]]
                for item in coverage["manual_review"]
            ],
        )
    )
    lines.extend(["", "## Disabled Registry Sources", ""])
    lines.append(
        table(
            ["ID", "Name", "Group", "Criticality", "Method", "Reason"],
            [
                [
                    item["id"],
                    item["name"],
                    item["source_group"],
                    item["criticality"],
                    item["fetch_method"],
                    "disabled in source_registry",
                ]
                for item in coverage["disabled"]
            ],
        )
    )
    lines.extend(["", "## AIHOT Discovered Sources", ""])
    lines.append(counter_table(coverage["aihot_source_names"], ("AIHOT source_name", "Items")))
    lines.extend(["", "## All Collected Source Names", ""])
    lines.append(counter_table(coverage["connector_source_names"], ("source_name", "Items")))
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Report coverage of the source asset registry against collected data.")
    parser.add_argument("--registry", required=True)
    parser.add_argument("--db", required=True)
    parser.add_argument("--date", help="Daily bucket. Defaults to latest source_items bucket.")
    parser.add_argument("--output")
    args = parser.parse_args()

    registry_path = Path(args.registry).expanduser().resolve()
    db_path = Path(args.db).expanduser().resolve()
    registry = load_registry(registry_path)
    conn = connect(db_path)
    daily_bucket = args.date or latest_bucket(conn)
    rows = source_item_rows(conn, daily_bucket)
    sources = registry_items(registry)
    coverage = build_coverage(sources, rows)
    report = render_report(daily_bucket, registry, sources, rows, coverage)

    output = Path(args.output).expanduser().resolve() if args.output else db_path.parent / "reports" / f"{daily_bucket}.source_coverage_report.md"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(report, encoding="utf-8")
    print(json.dumps({
        "date": daily_bucket,
        "registry_sources": len(sources),
        "source_items": len(rows),
        "covered": len(coverage["covered"]),
        "gaps": len(coverage["gaps"]),
        "web_monitor_gaps": len(coverage["web_monitor_gaps"]),
        "fallback_only": len(coverage["fallback_only"]),
        "manual_review": len(coverage["manual_review"]),
        "disabled": len(coverage["disabled"]),
        "report": str(output),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
