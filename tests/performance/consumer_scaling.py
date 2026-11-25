"""Kafka consumer scaling (REQ-PERF-04): the same backlog drained by 1 consumer, 3 consumers in one group, and 2 groups of 1.

    docker compose up -d --wait kafka mongo        (MONGO_PORT=27018 if 27017 is taken)
    MONGO_URL=mongodb://127.0.0.1:27018 .venv/bin/python tests/performance/consumer_scaling.py --out docs/evidence/perf/kafka

Every run makes its own 3-partition topic, produces `--messages` envelopes into it, then starts the consumers (separate
processes running the event logger's real writer, `EventLogWriter`, from analytics-service: one MongoDB insert per message
and a synchronous offset commit after each) and times how long until every message is stored. The database is `perf_bench`,
dropped at the end; the topics are deleted. Writes scaling.csv (per run), scaling_summary.csv, scaling.json and a graph of
the first run of each case (messages stored over time).
"""
from __future__ import annotations

import argparse
import csv
import json
import multiprocessing as mp
import os
import platform
import statistics
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / p) for p in ("shared/event-contracts/src", "shared/platform/src", "shared/api-contract/src",
                                        "services/analytics-service", "tests/performance")]
BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", "127.0.0.1:9092")
MONGO = os.environ.get("MONGO_URL", "mongodb://127.0.0.1:27017")
CASES = {"1 consumer": [("g1", 1)], "3 consumers, one group": [("g1", 3)], "2 groups, 1 consumer each": [("g1", 1), ("g2", 1)]}


def worker(topic: str, group: str, stop) -> None:
    from app.logger.event_log import EventLogWriter
    from platform_kit import ConsumerRunner
    from pymongo import MongoClient

    writer = EventLogWriter(MongoClient(MONGO)["perf_bench"][f"log_{group}"])
    runner = ConsumerRunner(BOOTSTRAP, f"{topic}-{group}", [topic], writer, auto_offset_reset="earliest")
    runner.run(stop.is_set)
    runner.close()


def produce(topic: str, count: int) -> None:
    from confluent_kafka import Producer

    p = Producer({"bootstrap.servers": BOOTSTRAP})
    for i in range(count):
        env = {"event_type": "property.viewed", "trace_id": f"trace-{i:08d}", "timestamp": "2026-11-24T12:00:00.000Z",
               "actor_id": "perf", "entity": {"type": "property", "id": f"property-{i % 50}"}, "payload": {"n": i},
               "idempotency_key": f"perf-{topic}-{i}"}
        p.produce(topic, json.dumps(env).encode(), key=str(i % 50).encode())
        p.poll(0)
    p.flush(30)


def one_run(case: str, messages: int) -> dict:
    from confluent_kafka.admin import AdminClient, NewTopic
    from pymongo import MongoClient

    topic = f"perfscale-{uuid.uuid4().hex[:8]}"
    admin = AdminClient({"bootstrap.servers": BOOTSTRAP})
    admin.create_topics([NewTopic(topic, num_partitions=3, replication_factor=1)])[topic].result(15)
    time.sleep(1)
    produce(topic, messages)
    db = MongoClient(MONGO)["perf_bench"]
    plan = CASES[case]
    for group, _ in plan:
        db[f"log_{group}"].drop()
        db[f"log_{group}"].create_index([("idempotency_key", 1), ("topic", 1)], unique=True)
    stop = mp.Event()
    procs = [mp.Process(target=worker, args=(topic, g, stop)) for g, n in plan for _ in range(n)]
    started = time.monotonic()
    [p.start() for p in procs]
    series, first = [], None
    while time.monotonic() - started < 180:
        counts = [db[f"log_{g}"].count_documents({}) for g, _ in plan]
        now = time.monotonic() - started
        series.append((round(now, 2), min(counts)))
        if first is None and max(counts) > 0:
            first = now
        if min(counts) >= messages:
            break
        time.sleep(0.25)
    done = time.monotonic() - started
    stop.set()
    [p.join(20) for p in procs]
    [p.terminate() for p in procs if p.is_alive()]
    admin.delete_topics([topic])
    first = first if first is not None else done
    return {"case": case, "messages": messages, "stored": series[-1][1], "seconds_total": round(done, 2),
            "seconds_to_first_message": round(first, 2), "msgs_per_s_after_first": round(messages / max(done - first, 0.01)),
            "series": series}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--messages", type=int, default=3000)
    ap.add_argument("--repeats", type=int, default=5)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    runs = []
    for _ in range(args.repeats):  # the cases take turns, so warm-up and drift do not favour whichever runs last
        for case in CASES:
            run = one_run(case, args.messages)
            runs.append(run)
            print({k: v for k, v in run.items() if k != "series"}, flush=True)
    cols = ["case", "messages", "stored", "seconds_total", "seconds_to_first_message", "msgs_per_s_after_first"]
    with open(f"{args.out}/scaling.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(runs)
    summary = [{"case": c, "runs": args.repeats,
                "median_msgs_per_s_after_first": statistics.median(r["msgs_per_s_after_first"] for r in runs if r["case"] == c),
                "median_seconds_total": statistics.median(r["seconds_total"] for r in runs if r["case"] == c),
                "median_seconds_to_first_message": statistics.median(r["seconds_to_first_message"] for r in runs if r["case"] == c)}
               for c in CASES]
    with open(f"{args.out}/scaling_summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0]))
        w.writeheader()
        w.writerows(summary)
    with open(f"{args.out}/scaling.json", "w") as f:
        json.dump({"when": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "messages_per_run": args.messages,
                   "partitions": 3, "machine": {"platform": platform.platform(), "python": platform.python_version(),
                                                "cpus": os.cpu_count()},
                   "note": "broker, MongoDB, producer and consumers all on one machine; one insert and one synchronous commit per message"},
                  f, indent=2)
    from svgchart import line_chart

    curves = {}
    for c in CASES:
        first_run = next(r for r in runs if r["case"] == c)
        by_second: dict[int, int] = {}
        for t, n in first_run["series"]:
            by_second[int(t)] = n
        curves[c] = sorted(by_second.items())
    line_chart(f"{args.out}/scaling.svg", "Messages stored over time (first run of each case)", "seconds", "messages stored",
               {c: [(float(t), float(n)) for t, n in pts] for c, pts in curves.items()})
    from pymongo import MongoClient

    MongoClient(MONGO).drop_database("perf_bench")
