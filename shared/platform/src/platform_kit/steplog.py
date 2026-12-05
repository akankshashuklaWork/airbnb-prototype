"""Structured step log (R-8.6): trace_id, event_type, service, timestamp, latency, status, error for every important step.

Every record is written as a JSON line to stdout. With STEP_LOG_MONGO=1 and MONGO_URL set, the default sink also
writes it to the Mongo `step_log` collection (ADR-013) from a background thread, so the trace explorer can show each
step's latency. The Mongo write is fire-and-forget: a full buffer or an unreachable Mongo drops the record and never
slows or breaks message handling.
"""
from __future__ import annotations

import json
import os
import queue
import sys
import threading
from collections.abc import Callable
from datetime import datetime
from typing import Any

from event_contracts import utc_now_iso

Sink = Callable[[dict[str, Any]], None]


def stdout_sink(record: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(record, separators=(",", ":"), default=str) + "\n")
    sys.stdout.flush()


def _as_datetime(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return value
    return value


class MongoStepWriter:
    def __init__(self, insert: Callable[[dict[str, Any]], Any], capacity: int = 1000):
        self._insert = insert
        self._queue: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=capacity)
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self.dropped = 0

    def __call__(self, record: dict[str, Any]) -> None:
        self._start()
        try:
            self._queue.put_nowait({**record, "timestamp": _as_datetime(record.get("timestamp"))})
        except queue.Full:
            self.dropped += 1

    def _start(self) -> None:
        with self._lock:
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(target=self._drain, name="step-log-writer", daemon=True)
                self._thread.start()

    def _drain(self) -> None:
        while True:
            record = self._queue.get()
            try:
                self._insert(record)
            except Exception:
                self.dropped += 1
            finally:
                self._queue.task_done()

    def flush(self, timeout: float = 5.0) -> bool:
        done = threading.Event()

        def wait() -> None:
            self._queue.join()
            done.set()

        threading.Thread(target=wait, daemon=True).start()
        return done.wait(timeout)


_mongo_writer: MongoStepWriter | None = None
_writer_lock = threading.Lock()


def mongo_step_writer() -> MongoStepWriter | None:
    global _mongo_writer
    if os.getenv("STEP_LOG_MONGO") != "1" or not os.getenv("MONGO_URL"):
        return None
    with _writer_lock:
        if _mongo_writer is None:
            try:
                from pymongo import MongoClient
            except ImportError:
                return None
            client = MongoClient(os.environ["MONGO_URL"], serverSelectionTimeoutMS=2000, tz_aware=True)
            collection = client[os.getenv("MONGO_DB", "rental_mongo")]["step_log"]
            _mongo_writer = MongoStepWriter(collection.insert_one)
        return _mongo_writer


def default_sink() -> Sink:
    writer = mongo_step_writer()
    if writer is None:
        return stdout_sink

    def both(record: dict[str, Any]) -> None:
        stdout_sink(record)
        writer(record)

    return both


class StepLogger:
    def __init__(self, service: str, sink: Sink | None = None):
        self.service = service
        self.sink = sink or default_sink()

    def log(
        self,
        *,
        trace_id: str | None,
        event_type: str,
        status: str,
        latency_ms: float | None = None,
        error: str | None = None,
        **extra: Any,
    ) -> dict[str, Any]:
        record = {
            "trace_id": trace_id,
            "event_type": event_type,
            "service": self.service,
            "timestamp": utc_now_iso(),
            "latency_ms": None if latency_ms is None else round(latency_ms, 2),
            "status": status,
            "error": error,
            **extra,
        }
        try:
            self.sink(record)
        except Exception:  # logging must never break message handling
            pass
        return record
