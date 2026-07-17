#!/usr/bin/env python3
import argparse
import json
import re
from datetime import datetime
from pathlib import Path

from briefing import build_briefing_data
from briefing_config import load_simple_yaml
from collect import load_config, resolve_input_path, resolve_runtime_path
from db import connect, init_db


def contains_chinese(value: str | None) -> bool:
    return bool(re.search(r"[\u3400-\u9fff]", value or ""))


def validate_briefing(conn, daily_bucket: str, template: dict, output_dir: Path, window_hours: int | None = None) -> dict:
    briefing = build_briefing_data(conn, daily_bucket, template, window_hours)
    errors = []
    rows = briefing.get("full_rows") or []
    if not rows:
        errors.append("no briefing rows")
    for row in rows:
        if not contains_chinese(row.get("title")):
            errors.append(f"English-only title: {row.get('cluster_uid')}")
        if not contains_chinese(row.get("summary")):
            errors.append(f"English-only summary: {row.get('cluster_uid')}")
    for suffix in ("md", "html"):
        path = output_dir / f"{daily_bucket}.ai-hot-brief.{suffix}"
        if not path.exists() or path.stat().st_size == 0:
            errors.append(f"missing or empty output: {path}")
    return {"date": daily_bucket, "selected_items": len(rows), "errors": errors, "status": "failed" if errors else "ok"}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--date")
    parser.add_argument("--hours", type=int)
    args = parser.parse_args()
    config_path = resolve_input_path(args.config)
    config = load_config(str(config_path))
    daily_bucket = args.date or datetime.now().date().isoformat()
    template_path = config_path.with_name("briefing_template.yaml")
    template = load_simple_yaml(str(template_path)).get("briefing") or {}
    conn = connect(config["project"]["database_path"])
    init_db(conn)
    output_dir = Path(resolve_runtime_path(template.get("output_dir")) or Path(config["project"]["data_dir"]) / "briefings")
    result = validate_briefing(conn, daily_bucket, template, output_dir, args.hours)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["errors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
