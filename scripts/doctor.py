#!/usr/bin/env python3
import argparse
import json
import sqlite3
import sys
import tempfile
from pathlib import Path
from zoneinfo import ZoneInfo

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from collect import load_config


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config/sources.yaml")
    parser.add_argument("--network", action="store_true", help="Also check external API connectivity")
    args = parser.parse_args()

    checks: list[dict] = []
    checks.append(check_python())
    checks.append(check_yaml())
    config = load_config(args.config)
    checks.append(check_timezone(config))
    checks.append(check_sqlite())
    checks.extend(check_paths(config))
    if args.network:
        checks.append(check_aihot())

    status = "ok" if all(item["status"] == "ok" for item in checks) else "failed"
    print(json.dumps({"status": status, "checks": checks}, ensure_ascii=False, indent=2))
    if status != "ok":
        raise SystemExit(1)


def check_python() -> dict:
    ok = sys.version_info >= (3, 11)
    return {"name": "python_version", "status": "ok" if ok else "failed", "detail": sys.version.split()[0]}


def check_yaml() -> dict:
    try:
        import yaml  # noqa: F401
    except ImportError:
        return {"name": "pyyaml", "status": "failed", "detail": "Install requirements.txt"}
    return {"name": "pyyaml", "status": "ok", "detail": "available"}


def check_timezone(config: dict) -> dict:
    timezone_name = config.get("project", {}).get("timezone", "Asia/Shanghai")
    try:
        ZoneInfo(timezone_name)
    except Exception as exc:
        return {"name": "timezone", "status": "failed", "detail": f"{timezone_name}: {exc}"}
    return {"name": "timezone", "status": "ok", "detail": timezone_name}


def check_sqlite() -> dict:
    try:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "doctor.sqlite"
            conn = sqlite3.connect(path)
            conn.execute("CREATE TABLE smoke_test (id INTEGER PRIMARY KEY)")
            conn.close()
    except Exception as exc:
        return {"name": "sqlite", "status": "failed", "detail": str(exc)}
    return {"name": "sqlite", "status": "ok", "detail": sqlite3.sqlite_version}


def check_paths(config: dict) -> list[dict]:
    checks = []
    path_values = {
        "data_dir": config.get("project", {}).get("data_dir"),
        "database_parent": str(Path(config.get("project", {}).get("database_path")).parent),
        "raw_dir": config.get("collection", {}).get("raw_dir"),
        "report_dir": config.get("collection", {}).get("report_dir"),
    }
    for source_name, source in config.get("sources", {}).items():
        if source.get("profiles_path"):
            path_values[f"{source_name}.profiles_path"] = source["profiles_path"]
        if source.get("registry_path"):
            path_values[f"{source_name}.registry_path"] = source["registry_path"]
        if source.get("web_monitor_state_dir"):
            path_values[f"{source_name}.web_monitor_state_dir"] = source["web_monitor_state_dir"]

    for name, value in path_values.items():
        path = Path(value)
        if name.endswith((".profiles_path", ".registry_path")):
            status = "ok" if path.exists() else "failed"
            detail = str(path)
        else:
            try:
                path.mkdir(parents=True, exist_ok=True)
                marker = path / ".doctor-write-test"
                marker.write_text("ok", encoding="utf-8")
                marker.unlink()
                status = "ok"
                detail = str(path)
            except Exception as exc:
                status = "failed"
                detail = f"{path}: {exc}"
        checks.append({"name": name, "status": status, "detail": detail})
    return checks


def check_aihot() -> dict:
    try:
        from adapters.aihot import BASE_URL, _get_json

        data = _get_json(f"{BASE_URL}/daily")
        detail = f"date={data.get('date')}, sections={len(data.get('sections', []))}"
    except Exception as exc:
        return {"name": "aihot_network", "status": "failed", "detail": str(exc)}
    return {"name": "aihot_network", "status": "ok", "detail": detail}


if __name__ == "__main__":
    main()
