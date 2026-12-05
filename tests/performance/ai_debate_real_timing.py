from __future__ import annotations

import argparse
import asyncio
import csv
import json
import os
import platform
import statistics
import sys
import time
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests/performance")]

import httpx  # noqa: E402
import jwt  # noqa: E402
import websockets  # noqa: E402
from svgchart import line_chart  # noqa: E402

STAGES = {
    "first_opinion": "debate.round.0.opinion",
    "first_challenge": "debate.round.1.challenge",
    "verdict": "ai.results.final",
    "explanation": "ai.results.explained",
}
DONE = "ai.results.explained"


def token(sub: str) -> str:
    return jwt.encode(
        {"sub": sub, "role": "guest", "exp": int(time.time()) + 3600},
        os.environ.get("JWT_SECRET", "change-me-dev-only"),
        algorithm="HS256",
    )


def request_text(n: int, start: date) -> str:
    check_in = start + timedelta(days=7 * n)
    check_out = check_in + timedelta(days=2)
    budget = (200, 220, 250, 230, 240)[n % 5]
    fmt = "%b %d, %Y"
    return (
        f"A stay in San Jose for 2 guests from {check_in.strftime(fmt)} to {check_out.strftime(fmt)}, "
        f"under ${budget} a night, with parking and a kitchen, rating 4.5+"
    )


def instant(value: str) -> float:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC).timestamp()


async def one_debate(api: str, tok: str, text: str, n: int, limit: float) -> tuple[dict, list[dict]]:
    async with httpx.AsyncClient(base_url=api, headers={"Authorization": f"Bearer {tok}"}, timeout=15) as client:
        asked = time.time()
        r = await client.post("/ai/requests", json={"request_text": text}, headers={"Idempotency-Key": f"real-timing-{time.time_ns()}-{n}"})
        r.raise_for_status()
        data = r.json()["data"]
    task_id, trace_id = data["task_id"], data["trace_id"]
    received: list[dict] = []
    ws_url = f"{api.replace('http', 'ws')}/ai/tasks/{task_id}/stream?token={tok}"
    async with websockets.connect(ws_url) as ws:
        deadline = time.monotonic() + limit
        while time.monotonic() < deadline:
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=max(0.1, deadline - time.monotonic()))
            except TimeoutError:
                break
            got = time.time()
            m = json.loads(raw)
            if m.get("type") not in ("debate_message", "final", "explained") or not m.get("timestamp"):
                continue
            received.append({
                "debate": n,
                "event_type": m["event_type"],
                "replay": bool(m.get("replay")),
                "created_s": instant(m["timestamp"]),
                "received_s": got,
            })
            if m["event_type"] == DONE:
                break
    created = {}
    for row in received:
        created.setdefault(row["event_type"], row["created_s"])
    row: dict = {"debate": n, "task_id": task_id, "trace_id": trace_id, "request": text}
    for name, et in STAGES.items():
        row[f"{name}_s"] = round(created[et] - asked, 3) if et in created else None
    row["finished"] = DONE in created
    for msg in received:
        msg["delivery_ms"] = round((msg["received_s"] - msg["created_s"]) * 1000, 1)
    return row, received


def pct(values: list[float], p: float) -> float:
    s = sorted(values)
    return s[min(len(s) - 1, max(0, round(p * len(s)) - 1))]


def summary(values: list[float]) -> dict:
    return {
        "n": len(values),
        "median": round(statistics.median(values), 3),
        "p95": round(pct(values, 0.95), 3),
        "min": round(min(values), 3),
        "max": round(max(values), 3),
    }


async def main(args) -> int:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    tok = token(args.guest)
    start = date.fromisoformat(args.first_check_in)
    rows, messages = [], []
    for n in range(args.debates):
        row, received = await one_debate(args.api, tok, request_text(n, start), n, args.limit)
        rows.append(row)
        messages.extend(received)
        print({k: row[k] for k in row if k.endswith("_s") or k in ("debate", "trace_id", "finished")}, flush=True)
        await asyncio.sleep(args.pause)
    live = [m["delivery_ms"] for m in messages if not m["replay"]]
    stages = {name: summary([r[f"{name}_s"] for r in rows if r[f"{name}_s"] is not None]) for name in STAGES if any(r[f"{name}_s"] is not None for r in rows)}
    result = {
        "when": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "debates": args.debates,
        "finished": sum(1 for r in rows if r["finished"]),
        "seconds_after_request": stages,
        "websocket_delivery_ms_live_messages": summary(live) if live else None,
        "replayed_messages_excluded": sum(1 for m in messages if m["replay"]),
        "machine": {"platform": platform.platform(), "python": platform.python_version(), "cpus": os.cpu_count()},
        "setup": {
            "agents": "real agent processes from make services-up (parser qwen3:8b via Ollama, matcher, value, risk, auditor, chair, explainer)",
            "semantic_cache": os.environ.get("SEMANTIC_CACHE", "off (service default)"),
            "stream": "the WebSocket endpoint polls MongoDB every ws_poll_seconds (default 0.5 s), so delivery includes that wait",
            "sequential": f"one debate at a time, {args.pause} s apart, each with different dates and budget",
        },
    }
    (out / "real_debate_timing.json").write_text(json.dumps(result, indent=2) + "\n")
    with open(out / "debate_stages.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(out / "websocket_delivery.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["debate", "event_type", "replay", "created_s", "received_s", "delivery_ms"])
        w.writeheader()
        w.writerows(messages)
    line_chart(
        str(out / "debate_stages.svg"),
        "Real debates: seconds from the request to each stage",
        "debate number",
        "seconds after the request",
        {name: [(float(r["debate"]), r[f"{name}_s"]) for r in rows if r[f"{name}_s"] is not None] for name in STAGES},
    )
    print(json.dumps({k: result[k] for k in ("finished", "seconds_after_request", "websocket_delivery_ms_live_messages")}, indent=2))
    return 0 if result["finished"] == args.debates else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Time real AI debates end to end and the WebSocket delivery of their messages")
    ap.add_argument("--api", default="http://127.0.0.1:8007")
    ap.add_argument("--debates", type=int, default=10)
    ap.add_argument("--pause", type=float, default=2.0)
    ap.add_argument("--limit", type=float, default=120.0)
    ap.add_argument("--guest", default="guest-perf-real")
    ap.add_argument("--first-check-in", default="2027-02-01")
    ap.add_argument("--out", required=True)
    sys.exit(asyncio.run(main(ap.parse_args())))
