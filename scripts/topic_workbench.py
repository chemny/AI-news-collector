#!/usr/bin/env python3
"""Local AIHOT topic workbench with an optional Jev selection gate.

Run from the skill directory:
    python3 scripts/topic_workbench.py

The UI is deliberately local-only.  AIHOT is read through its public API and
Jev credentials stay in this process; they are never sent to the browser.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from adapters import aihot


ROOT = Path(__file__).resolve().parents[1]
ASSET = ROOT / "assets" / "topic-workbench.html"
TZ = ZoneInfo("Asia/Shanghai")
MAX_EVALUATIONS = 30


def parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def compact(value: str | None, limit: int) -> str:
    value = " ".join((value or "").split())
    return value if len(value) <= limit else value[: limit - 1].rstrip() + "…"


def topic_angle(item: dict) -> str:
    category = item.get("category") or "AI 动态"
    title = item.get("title") or "这条 AI 动态"
    templates = {
        "ai-models": "不只看发布：它对模型选择、成本和真实体验意味着什么？",
        "ai-products": "从产品更新切入：普通用户和团队的工作流会怎么变？",
        "research": "把研究结论翻成实践问题：现在能做什么，还不能做什么？",
        "industry": "从事件本身延伸：这对 AI 产品竞争与使用者决策有什么影响？",
        "tip": "把观点落到可复用的方法：读者明天可以怎么试？",
    }
    return templates.get(category, f"围绕“{compact(title, 22)}”解释其背景、影响与可执行启发。")


def normalize_items(hours: int) -> list[dict]:
    end = datetime.now(TZ)
    start = end - timedelta(hours=hours)
    raw = aihot.fetch({"mode": "all", "take": 100}, start, end)
    rows: list[dict] = []
    for item in raw:
        published = parse_time(item.get("publishedAt"))
        if not published or published < start.astimezone(timezone.utc) or published > end.astimezone(timezone.utc):
            continue
        rows.append({
            "id": item.get("id") or item.get("permalink") or item.get("url"),
            "title": compact(item.get("title"), 90),
            "summary": compact(item.get("summary"), 240),
            "source": item.get("source") or "AIHOT",
            "published_at": published.astimezone(TZ).isoformat(),
            "category": item.get("category") or "other",
            "heat": float(item.get("score") or 0),
            "url": item.get("url") or item.get("permalink") or "",
            "permalink": item.get("permalink") or "",
        })
    return sorted(rows, key=lambda row: (row["heat"], row["published_at"]), reverse=True)


def mock_decision(item: dict) -> dict:
    """Transparent fallback for interface testing before a Jev key is configured."""
    heat = min(item["heat"] / 100, 1)
    text = f"{item['title']} {item['summary']}"
    low_signal = any(token in text for token in ("传闻", "讨论", "你觉得", "预热"))
    newsworthy = round(max(0.1, heat - (0.22 if low_signal else 0)), 2)
    wechat_fit = round(min(0.92, 0.38 + heat * 0.45 + (0.1 if len(item["summary"]) > 80 else 0)), 2)
    risk = round(0.55 if low_signal else 0.16, 2)
    if newsworthy >= 0.65 and wechat_fit >= 0.65 and risk < 0.35:
        tier = "主推"
    elif newsworthy >= 0.45 and risk < 0.55:
        tier = "观察"
    else:
        tier = "排除"
    return {
        "mode": "demo",
        "newsworthy": newsworthy,
        "wechat_fit": wechat_fit,
        "risk": risk,
        "tier": tier,
        "reason": "演示排序：请配置 Jev API Key 后获取真实语义判断。",
        "angle": topic_angle(item),
    }


def answer_probability(answer: dict | None, *names: str) -> float:
    answer = answer or {}
    for name in names:
        value = answer.get(name)
        if isinstance(value, (int, float)):
            return round(float(value), 3)
    return 0.0


def answer_choice(answer: dict | None) -> str:
    answer = answer or {}
    for key in ("choice", "value", "answer"):
        if isinstance(answer.get(key), str):
            return answer[key]
    return "观察"


def call_jev(item: dict) -> dict:
    gateway_key = os.environ.get("AI_GATEWAY_API_KEY")
    typesafe_key = os.environ.get("TYPESAFE_API_KEY")
    if gateway_key:
        endpoint = "https://ai-gateway.vercel.sh/typesafe/v1/systemone"
        token = gateway_key
        model = "typesafe-ai/jev"
    elif typesafe_key:
        endpoint = "https://api.typesafe.ai/v1/systemone"
        token = typesafe_key
        model = "jev-latest"
    else:
        return mock_decision(item)

    state = {
        "item": item,
        "editorial_policy": {
            "audience": "关注 AI、Agent 与生产力工具的中文公众号读者",
            "goal": "选择今天值得独立写成一篇公众号文章的 AI 新闻",
            "reject": ["无实质信息的讨论", "未证实传闻", "纯促销", "与 AI 无关"],
        },
    }
    payload = {
        "model": model,
        "state": json.dumps(state, ensure_ascii=False),
        "questions": {
            "newsworthy": {
                "type": "noul",
                "instructions": "Given `item`, is this a substantive and fresh AI development rather than social noise, a rumor, or promotion?",
            },
            "wechat_fit": {
                "type": "noul",
                "instructions": "Given the stated audience, can this item support a useful Chinese WeChat article with context and a practical implication?",
            },
            "risk": {
                "type": "noul",
                "instructions": "Is there a material risk that the item is misleading, unsupported by its provided evidence, or too speculative to recommend today?",
            },
            "tier": {
                "type": "choice",
                "instructions": "Choose the editorial disposition for this item.",
                "criteria": {
                    "主推": "Substantive, timely, credible, and strong enough to be a main WeChat topic today.",
                    "观察": "Potentially useful but too narrow, weakly evidenced, or better held for later context.",
                    "排除": "Not suitable today because it is noise, rumor, insufficiently substantive, or off-topic.",
                },
            },
        },
    }
    request = Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=45) as response:
            body = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Jev 请求失败（HTTP {exc.code}）：{compact(detail, 240)}") from exc
    except URLError as exc:
        raise RuntimeError(f"无法连接 Jev：{exc.reason}") from exc

    answers = body.get("answers") or {}
    return {
        "mode": "jev",
        "newsworthy": answer_probability(answers.get("newsworthy"), "noul", "probability"),
        "wechat_fit": answer_probability(answers.get("wechat_fit"), "noul", "probability"),
        "risk": answer_probability(answers.get("risk"), "noul", "probability"),
        "tier": answer_choice(answers.get("tier")),
        "reason": "Jev 基于新闻证据和公众号选题规则完成判断。",
        "angle": topic_angle(item),
        "raw": answers,
    }


def classify(items: list[dict]) -> dict:
    evaluated = []
    for item in items[:MAX_EVALUATIONS]:
        decision = call_jev(item)
        row = {**item, "decision": decision}
        evaluated.append(row)
    evaluated.sort(
        key=lambda row: (row["decision"]["tier"] == "主推", row["decision"]["wechat_fit"] + row["decision"]["newsworthy"] - row["decision"]["risk"]),
        reverse=True,
    )
    columns = {"主推": [], "观察": [], "排除": []}
    for row in evaluated:
        columns.get(row["decision"]["tier"], columns["观察"]).append(row)
    return {"columns": columns, "evaluated": len(evaluated), "mode": evaluated[0]["decision"]["mode"] if evaluated else "demo"}


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:
        print("[topic-workbench] " + format % args)

    def send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path, _, query = self.path.partition("?")
        if path == "/":
            body = ASSET.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/api/news":
            from urllib.parse import parse_qs
            try:
                hours = int(parse_qs(query).get("hours", ["24"])[0])
                if hours not in {12, 24, 48}:
                    raise ValueError
                self.send_json(200, {"hours": hours, "items": normalize_items(hours)})
            except Exception as exc:  # public API errors are shown in the page
                self.send_json(502, {"error": f"AIHOT 拉取失败：{exc}"})
            return
        self.send_error(404)

    def do_POST(self) -> None:
        if self.path != "/api/evaluate":
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            items = payload.get("items") or []
            if not isinstance(items, list) or not items:
                raise ValueError("请先拉取新闻，再运行选题判断。")
            self.send_json(200, classify(items))
        except (ValueError, json.JSONDecodeError) as exc:
            self.send_json(400, {"error": str(exc)})
        except RuntimeError as exc:
            self.send_json(502, {"error": str(exc)})


def main() -> None:
    port = int(os.environ.get("TOPIC_WORKBENCH_PORT", "8787"))
    print(f"公众号选题台已启动：http://127.0.0.1:{port}")
    print("Jev：设置 AI_GATEWAY_API_KEY（推荐）或 TYPESAFE_API_KEY 后启用真实判断。")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
