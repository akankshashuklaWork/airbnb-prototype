"""How fast the AI pipeline moves a message to the browser (REQ-PERF-03 pipeline part, REQ-PERF-07 for the AI stream).

    # Kafka, MongoDB, ai-service (:8007) and the recorder running (see the end of this docstring)
    .venv/bin/python tests/performance/ai_stream_latency.py --out docs/evidence/perf/ai

Two measurements, both with STAND-IN agents (a script publishes the events at once, so agent "thinking time" is zero: what
you see is the cost of the plumbing, a floor that real agents add their own time to):
  A. `--debates` (default 10) full debates, a stand-in agent answering every 0.3 s: how long after POST /ai/requests the
     first agent opinion, the first challenge and the final result reach a WebSocket client (this includes the 0.3 s steps),
     and, separately, how long each took from being published to reaching the client (the plumbing alone).
  B. `--events` (default 100) single messages published 100 ms apart for one task: from just before the producer sends to
     the moment the WebSocket client receives it (Kafka -> recorder -> MongoDB -> the stream's 0.5 s poll -> socket).
Writes debate_stages.csv, event_latency.csv, ai_latency.json and ai_latency.svg. Clock: one machine, one monotonic clock.

Start the services:  MONGO_URL=... MONGO_DB=perf_ai uvicorn app.main:create_ai_app --factory --port 8007  (from services/ai-service,
with PYTHONPATH=shared/event-contracts/src:shared/platform/src:shared/api-contract/src) and, in another shell,
MONGO_URL=... MONGO_DB=perf_ai python -m app.recorder.run.   Env: JWT_SECRET (default change-me-dev-only).
"""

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
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / p) for p in ("shared/event-contracts/src", "shared/platform/src", "tests/performance")]

import httpx  # noqa: E402
import jwt  # noqa: E402
import websockets  # noqa: E402
from event_contracts import get_registry, sample_envelope  # noqa: E402
from platform_kit import ValidatingProducer  # noqa: E402
from svgchart import line_chart  # noqa: E402

BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", "127.0.0.1:9092")
STEP_PAUSE = 0.3
TEXT = "Two nights in San Jose for two, under $250, parking and a kitchen, rating 4.5+"


def token() -> str:
    return jwt.encode(
        {"sub": "guest-perf", "role": "guest", "exp": int(time.time()) + 1800},
        os.environ.get("JWT_SECRET", "change-me-dev-only"),
        algorithm="HS256",
    )


def publish(producer: ValidatingProducer, event_type: str, task_id: str, trace_id: str, key: str, **payload) -> float:
    env = sample_envelope(event_type, trace_id=trace_id, idempotency_key=key)
    env["payload"] = {**env["payload"], "task_id": task_id, **payload}
    sent = time.monotonic()
    producer.publish(get_registry().topic_for_event_type(event_type), env, flush=True)
    return sent


async def ask(client: httpx.AsyncClient, n: int) -> tuple[str, str, float]:
    sent = time.monotonic()
    r = await client.post(
        "/ai/requests", json={"request_text": TEXT}, headers={"Idempotency-Key": f"perf-{time.time_ns()}-{n}"}
    )
    r.raise_for_status()
    data = r.json()["data"]
    return data["task_id"], data["trace_id"], sent


async def stream(api: str, task_id: str, tok: str, sink: dict, until, ready: asyncio.Event) -> None:
    async with websockets.connect(f"{api.replace('http', 'ws')}/ai/tasks/{task_id}/stream?token={tok}") as ws:
        ready.set()
        async for raw in ws:
            m = json.loads(raw)
            if m.get("type") in ("debate_message", "final"):
                sink.setdefault(
                    m["event_type"]
                    + (":" + str(m["payload"].get("reason", "")) if m["event_type"].endswith("vote") else ""),
                    time.monotonic(),
                )
                sink.setdefault("_all", []).append((m["event_type"], m["payload"], time.monotonic()))
            if until(sink):
                return


async def debate(api: str, tok: str, producer: ValidatingProducer, n: int) -> dict:
    async with httpx.AsyncClient(base_url=api, headers={"Authorization": f"Bearer {tok}"}, timeout=15) as client:
        task_id, trace_id, t_ask = await ask(client, n)
    sink: dict = {}
    ready = asyncio.Event()
    watcher = asyncio.create_task(stream(api, task_id, tok, sink, lambda s: "ai.results.final" in s, ready))
    await ready.wait()
    loop = asyncio.get_running_loop()
    steps = [
        ("ai.requests.parsed", {}),
        *[("debate.round.0.opinion", {"agent": a}) for a in ("matcher", "risk", "value")],
        ("debate.round.1.challenge", {"challenge_id": "c1"}),
        ("ai.results.final", {"missing_agents": []}),
    ]
    published: dict[str, float] = {}
    for i, (et, pl) in enumerate(steps):
        sent = await loop.run_in_executor(
            None, lambda et=et, pl=pl, i=i: publish(producer, et, task_id, trace_id, f"p-{task_id}-{i}", **pl)
        )
        published.setdefault(et, sent)
        await asyncio.sleep(STEP_PAUSE)  # a stand-in agent "answers" every STEP_PAUSE seconds
    await asyncio.wait_for(watcher, 30)

    def ms(a: float, b: float) -> int:
        return round((a - b) * 1000)

    keys = {"opinion": "debate.round.0.opinion", "challenge": "debate.round.1.challenge", "verdict": "ai.results.final"}
    row: dict = {"debate": n}
    for name, key in keys.items():
        row[f"first_{name}_after_request_ms"] = ms(sink[key], t_ask)
        row[f"first_{name}_publish_to_browser_ms"] = ms(sink[key], published[key])
    return row


async def events(api: str, tok: str, producer: ValidatingProducer, count: int) -> list[float]:
    async with httpx.AsyncClient(base_url=api, headers={"Authorization": f"Bearer {tok}"}, timeout=15) as client:
        task_id, trace_id, _ = await ask(client, 9999)
    sink: dict = {}
    ready = asyncio.Event()
    want = {f"e{i}" for i in range(count)}
    watcher = asyncio.create_task(
        stream(
            api,
            task_id,
            tok,
            sink,
            lambda s: want <= {x for _, p, _ in s.get("_all", []) for x in p.get("reasons", [])},
            ready,
        )
    )
    await ready.wait()
    loop = asyncio.get_running_loop()
    sent = {}
    for i in range(count):
        sent[f"e{i}"] = await loop.run_in_executor(
            None,
            lambda i=i: publish(
                producer,
                "debate.round.0.opinion",
                task_id,
                trace_id,
                f"ev-{task_id}-{i}",
                agent=("matcher", "risk", "value")[i % 3],
                reasons=[f"e{i}"],
            ),
        )
        await asyncio.sleep(0.1)
    await asyncio.wait_for(watcher, 30)
    got = {r: t for _, p, t in sink["_all"] for r in p.get("reasons", [])}
    return [round((got[k] - sent[k]) * 1000, 1) for k in sorted(sent, key=lambda s: int(s[1:]))]


async def main(args) -> None:
    os.makedirs(args.out, exist_ok=True)
    tok, producer = token(), ValidatingProducer(BOOTSTRAP, "perf-ai")
    stages = []
    for n in range(args.debates):
        stages.append(await debate(args.api, tok, producer, n))
        print(stages[-1], flush=True)
    lat = await events(args.api, tok, producer, args.events)
    s = sorted(lat)
    stats = {
        "events": len(s),
        "p50_ms": round(statistics.median(s), 1),
        "p95_ms": s[int(0.95 * len(s)) - 1],
        "max_ms": s[-1],
        "min_ms": s[0],
    }
    print(stats, flush=True)
    for name, rows in (
        ("debate_stages.csv", stages),
        ("event_latency.csv", [{"event": i, "latency_ms": v} for i, v in enumerate(lat)]),
    ):
        with open(f"{args.out}/{name}", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    med = {k: statistics.median(r[k] for r in stages) for k in stages[0] if k != "debate"}
    with open(f"{args.out}/ai_latency.json", "w") as f:
        json.dump(
            {
                "when": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "debates": args.debates,
                "median_stage_ms": med,
                "event_latency": stats,
                "machine": {"platform": platform.platform(), "python": platform.python_version(), "cpus": os.cpu_count()},
                "note": "stand-in agents (zero think time); everything on one machine; the stream polls MongoDB every 0.5 s",
            },
            f,
            indent=2,
        )
    line_chart(
        f"{args.out}/ai_latency.svg",
        "Time from publish to the browser, per event (100 ms apart)",
        "event number",
        "milliseconds",
        {"latency": [(float(i), v) for i, v in enumerate(lat) if i % 5 == 0]},
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--api", default="http://127.0.0.1:8007")
    ap.add_argument("--debates", type=int, default=10)
    ap.add_argument("--events", type=int, default=100)
    ap.add_argument("--out", required=True)
    asyncio.run(main(ap.parse_args()))
