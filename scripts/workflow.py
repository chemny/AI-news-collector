#!/usr/bin/env python3
import argparse
import subprocess
import sys
from pathlib import Path

from collect import resolve_input_path


SCRIPT_DIR = Path(__file__).resolve().parent


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--mode", choices=["collect", "curate", "briefing", "intelligence", "full"], default="full")
    parser.add_argument("--date")
    parser.add_argument("--source")
    parser.add_argument("--hours", type=int, help="Rolling collection and curation window in hours")
    args = parser.parse_args()
    config_path = str(resolve_input_path(args.config))

    if args.mode in {"collect", "full", "intelligence"}:
        cmd = [sys.executable, str(SCRIPT_DIR / "collect.py"), "--config", config_path, "--mode", "daily"]
        if args.source:
            cmd.extend(["--source", args.source])
        if args.hours:
            cmd.extend(["--hours", str(args.hours)])
        run(cmd)

    if args.mode in {"curate", "full", "intelligence", "briefing"}:
        cmd = [sys.executable, str(SCRIPT_DIR / "curate.py"), "--config", config_path]
        if args.date:
            cmd.extend(["--date", args.date])
        if args.hours:
            cmd.extend(["--hours", str(args.hours)])
        run(cmd)

    if args.mode in {"briefing", "full"}:
        cmd = [sys.executable, str(SCRIPT_DIR / "briefing.py"), "--config", config_path]
        if args.date:
            cmd.extend(["--date", args.date])
        if args.hours:
            cmd.extend(["--hours", str(args.hours)])
        run(cmd)
        cmd = [sys.executable, str(SCRIPT_DIR / "validate_briefing.py"), "--config", config_path]
        if args.date:
            cmd.extend(["--date", args.date])
        if args.hours:
            cmd.extend(["--hours", str(args.hours)])
        run(cmd)


def run(cmd: list[str]) -> None:
    print("$ " + " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    main()
