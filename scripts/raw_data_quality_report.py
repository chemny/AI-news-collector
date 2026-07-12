#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Any
import re


FIELD_GROUPS = {
    "identity": [
        "raw_title",
        "raw_url",
        "source_name",
        "raw_published_at",
        "raw_author",
        "raw_author_handle",
    ],
    "body": [
        "raw_summary",
        "raw_content",
        "raw_language",
        "raw_category",
        "raw_content_type",
        "raw_tags_json",
    ],
    "engagement": [
        "raw_like_count",
        "raw_comment_count",
        "raw_repost_count",
        "raw_favorite_count",
        "raw_view_count",
        "raw_quote_count",
        "raw_reply_count",
        "raw_share_count",
        "raw_bookmark_count",
        "raw_impression_count",
    ],
    "provider": [
        "raw_source_type",
        "raw_platform",
        "raw_source_id",
        "raw_item_id",
        "raw_provider",
        "raw_provider_url",
        "raw_fetch_status",
        "raw_http_status",
    ],
}


def connect(path: Path) -> sqlite3.Connection:
    if not path.exists():
        raise SystemExit(f"Database not found: {path}")
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def latest_bucket(conn: sqlite3.Connection) -> str:
    row = conn.execute("SELECT max(daily_bucket) AS bucket FROM raw_source_records").fetchone()
    if not row or not row["bucket"]:
        raise SystemExit("No raw_source_records rows found.")
    return row["bucket"]


def table(headers: list[str], rows: list[list[Any]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        values = [str(value).replace("\n", " ").replace("|", "/") for value in row]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def is_present(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        stripped = value.strip()
        return stripped not in {"", "[]", "{}"}
    return True


def percent(count: int, total: int) -> str:
    if not total:
        return "0.0%"
    return f"{count / total * 100:.1f}%"


def load_payload(row: sqlite3.Row) -> dict[str, Any]:
    raw = row["raw_payload_json"]
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def infer_language_from_row(row: sqlite3.Row) -> str:
    value = row["raw_language"]
    if is_present(value):
        return str(value)
    text = " ".join(
        str(row[field] or "")
        for field in ("raw_title", "raw_summary", "raw_content")
    )
    zh = len(re.findall(r"[\u4e00-\u9fff]", text))
    en = len(re.findall(r"[A-Za-z]", text))
    if zh and en:
        return "mixed"
    if zh:
        return "zh"
    if en:
        return "en"
    return ""


def infer_content_type_from_row(row: sqlite3.Row) -> str:
    value = row["raw_content_type"]
    if is_present(value):
        return str(value)
    source_type = (row["raw_source_type"] or "").lower()
    platform = (row["raw_platform"] or "").lower()
    url = (row["raw_url"] or "").lower()
    title = (row["raw_title"] or "").lower()
    summary = (row["raw_summary"] or "").lower()
    text = f"{title} {summary}"
    if source_type == "paper" or "arxiv" in url:
        return "paper"
    if source_type == "github" or "github.com" in url:
        return "repo"
    if platform in {"x", "twitter"} or "x.com/" in url or "twitter.com/" in url:
        return "social_post"
    if "launch" in text or "release" in text or "发布" in text:
        return "launch"
    if "tutorial" in text or "how to" in text or "指南" in text:
        return "tutorial"
    if source_type or url:
        return "news"
    return ""


def rows_for_bucket(conn: sqlite3.Connection, daily_bucket: str) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT *
        FROM raw_source_records
        WHERE daily_bucket = ?
        ORDER BY id
        """,
        (daily_bucket,),
    ).fetchall()


def build_field_coverage(rows: list[sqlite3.Row]) -> list[list[Any]]:
    output = []
    total = len(rows)
    for group, fields in FIELD_GROUPS.items():
        for field in fields:
            present = sum(1 for row in rows if is_present(row[field]))
            output.append([group, field, present, total, percent(present, total)])
    return output


def build_collector_coverage(rows: list[sqlite3.Row]) -> list[list[Any]]:
    by_collector: dict[str, list[sqlite3.Row]] = {}
    for row in rows:
        by_collector.setdefault(row["collector"] or "unknown", []).append(row)
    output = []
    for collector, collector_rows in sorted(by_collector.items()):
        total = len(collector_rows)
        title = sum(1 for row in collector_rows if is_present(row["raw_title"]))
        url = sum(1 for row in collector_rows if is_present(row["raw_url"]))
        content = sum(1 for row in collector_rows if is_present(row["raw_content"]))
        summary = sum(1 for row in collector_rows if is_present(row["raw_summary"]))
        published = sum(1 for row in collector_rows if is_present(row["raw_published_at"]))
        author = sum(1 for row in collector_rows if is_present(row["raw_author"]) or is_present(row["raw_author_handle"]))
        engagement = sum(
            1
            for row in collector_rows
            if any(is_present(row[field]) for field in FIELD_GROUPS["engagement"])
        )
        inferred_language = sum(1 for row in collector_rows if is_present(infer_language_from_row(row)))
        inferred_content_type = sum(1 for row in collector_rows if is_present(infer_content_type_from_row(row)))
        output.append(
            [
                collector,
                total,
                percent(title, total),
                percent(url, total),
                percent(content, total),
                percent(summary, total),
                percent(published, total),
                percent(author, total),
                percent(engagement, total),
                percent(inferred_language, total),
                percent(inferred_content_type, total),
            ]
        )
    return output


def build_payload_keys(rows: list[sqlite3.Row], limit: int = 30) -> list[list[Any]]:
    counter: Counter[str] = Counter()
    for row in rows:
        counter.update(load_payload(row).keys())
    return [[key, count, percent(count, len(rows))] for key, count in counter.most_common(limit)]


def build_missing_examples(rows: list[sqlite3.Row], limit: int = 20) -> list[list[Any]]:
    examples = []
    for row in rows:
        missing = []
        for field in ("raw_title", "raw_url", "raw_published_at", "raw_content", "raw_summary", "raw_author"):
            if not is_present(row[field]):
                missing.append(field)
        if not missing:
            continue
        examples.append(
            [
                row["collector"],
                row["source_name"] or "",
                (row["raw_title"] or "")[:80],
                row["raw_url"] or "",
                ", ".join(missing),
            ]
        )
        if len(examples) >= limit:
            break
    return examples


def render_report(daily_bucket: str, rows: list[sqlite3.Row]) -> str:
    collector_counts = Counter(row["collector"] or "unknown" for row in rows)
    source_counts = Counter(row["source_name"] or "unknown" for row in rows)
    lines = [
        f"# Raw Data Quality Report · {daily_bucket}",
        "",
        "## Summary",
        "",
        f"- Raw records: `{len(rows)}`",
        f"- Collectors: `{len(collector_counts)}`",
        f"- Source names: `{len(source_counts)}`",
        "",
        "## By Collector",
        "",
        table(
            [
                "Collector",
                "Rows",
                "Title",
                "URL",
                "Content",
                "Summary",
                "Published at",
                "Author",
                "Engagement",
                "Inferred language",
                "Inferred content type",
            ],
            build_collector_coverage(rows),
        ),
        "",
        "Note: inferred fields are diagnostic only. They do not mean the upstream source provided those raw fields.",
        "",
        "## Field Coverage",
        "",
        table(["Group", "Field", "Present", "Total", "Coverage"], build_field_coverage(rows)),
        "",
        "## Top Payload Keys",
        "",
        table(["Payload key", "Rows", "Coverage"], build_payload_keys(rows)),
        "",
        "## Missing Field Examples",
        "",
        table(["Collector", "Source", "Title", "URL", "Missing fields"], build_missing_examples(rows)),
        "",
        "## Top Source Names",
        "",
        table(["Source name", "Rows"], [[name, count] for name, count in source_counts.most_common(40)]),
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Report field coverage in raw_source_records.")
    parser.add_argument("--db", required=True)
    parser.add_argument("--date", help="Daily bucket. Defaults to latest raw_source_records bucket.")
    parser.add_argument("--output")
    args = parser.parse_args()

    db_path = Path(args.db).expanduser().resolve()
    conn = connect(db_path)
    daily_bucket = args.date or latest_bucket(conn)
    rows = rows_for_bucket(conn, daily_bucket)
    report = render_report(daily_bucket, rows)
    output = Path(args.output).expanduser().resolve() if args.output else db_path.parent / "reports" / f"{daily_bucket}.raw_data_quality_report.md"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(report, encoding="utf-8")
    print(
        json.dumps(
            {
                "date": daily_bucket,
                "raw_records": len(rows),
                "collectors": len(set(row["collector"] for row in rows)),
                "report": str(output),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
