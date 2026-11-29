"""Run through cache_compare.py so configuration, equality checks and artifacts agree."""
from __future__ import annotations

import csv
import json
import os
import time
from pathlib import Path

from cache_compare import BenchmarkError, validate_response
from locust import HttpUser, constant, events, task

CONFIG = json.loads(Path(os.environ["SEARCH_BENCH_CONFIG"]).read_text())
FIELDS = ["elapsed_s", "workload", "latency_ms", "status", "cache", "strategy", "error"]
STREAM = None
WRITER = None
STARTED = None


@events.test_start.add_listener
def start(environment, **kwargs):
    global STREAM, WRITER, STARTED
    STREAM = Path(CONFIG["raw"]).open("w", newline="")
    WRITER = csv.DictWriter(STREAM, fieldnames=FIELDS)
    WRITER.writeheader()
    STARTED = time.perf_counter()


@events.test_stop.add_listener
def stop(environment, **kwargs):
    STREAM.close()
    Path(CONFIG["timing"]).write_text(json.dumps({"elapsed_s": time.perf_counter() - STARTED}))


class SearchUser(HttpUser):
    wait_time = constant(0)

    def on_start(self):
        self.index = 0

    @task
    def search(self):
        index = self.index % len(CONFIG["bodies"])
        self.index += 1
        started = time.perf_counter()
        with self.client.post("/properties/search", json=CONFIG["bodies"][index], name=f"search {index + 1}",
                              timeout=CONFIG["timeout"], catch_response=True) as response:
            elapsed = (time.perf_counter() - started) * 1000
            error, meta = "", {}
            try:
                payload = response.json()
                meta = payload.get("meta", {}) if isinstance(payload, dict) else {}
                validate_response(response.status_code, payload, response.headers.get("X-Cache", ""),
                                  CONFIG["mode"], CONFIG["expected"][index])
            except (BenchmarkError, ValueError, TypeError) as exc:
                error = str(exc)
                response.failure(error)
            if not isinstance(meta, dict):
                meta = {}
            WRITER.writerow({"elapsed_s": time.perf_counter() - STARTED, "workload": index + 1,
                             "latency_ms": elapsed, "status": response.status_code,
                             "cache": meta.get("cache", ""), "strategy": meta.get("strategy", ""), "error": error})
