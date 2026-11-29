"""invalidator_latency.py must time what really happened and always clean up its own fixture."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "performance" / "invalidator_latency.py"
SPEC = importlib.util.spec_from_file_location("invalidator_latency", SCRIPT)
bench = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bench)


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class Response:
    def __init__(self, data=None):
        self._data = data or {}

    def raise_for_status(self):
        return None

    def json(self):
        return {"data": self._data}


class FakeStack:
    """property-service bumps at once; the worker bumps `lag` seconds later (None = worker not running)."""

    def __init__(self, clock, lag=0.05, service_bumps=True):
        self.clock, self.lag, self.service_bumps = clock, lag, service_bumps
        self.ns, self.pending, self.calls = 0, [], []

    def post(self, path, json):
        self.calls.append(path)
        if path in ("/properties/create", "/properties/update"):
            self.clock.now += 0.004  # the request itself
            if self.service_bumps:
                self.ns += 1
            if self.lag is not None:
                self.pending.append(self.clock.now + self.lag)
        return Response({"property_id": "property-fixture"} if path == "/properties/create" else {})

    def read(self, key):
        assert key.startswith("search:ns:city:bench-inval-")  # only the fixture's own city is ever read
        due = [t for t in self.pending if t <= self.clock.now]
        self.pending = [t for t in self.pending if t > self.clock.now]
        self.ns += len(due)
        return self.ns


def test_times_the_request_and_the_workers_lag_per_update():
    clock = Clock()
    stack = FakeStack(clock, lag=0.05)
    rows, pid = bench.measure(stack, stack.read, updates=3, timeout=1, clock=clock, sleep=clock.sleep)
    assert pid == "property-fixture" and [r["update"] for r in rows] == [1, 2, 3]
    assert all(r["update_http_ms"] == pytest.approx(4) for r in rows)
    assert all(50 <= r["worker_lag_ms"] <= 52 for r in rows)  # 1 ms polling
    assert stack.calls[-1] == "/properties/delete"


def test_worker_not_running_is_an_error_and_the_fixture_is_still_deleted():
    clock = Clock()
    stack = FakeStack(clock, lag=None)
    with pytest.raises(bench.MeasureError, match="cache-invalidator"):
        bench.measure(stack, stack.read, updates=2, timeout=0.5, clock=clock, sleep=clock.sleep)
    assert stack.calls == ["/properties/create", "/properties/delete"]


def test_a_missing_service_bump_is_reported_not_hidden_by_the_worker():
    clock = Clock()
    stack = FakeStack(clock, lag=0.01, service_bumps=False)
    with pytest.raises(bench.MeasureError):
        bench.measure(stack, stack.read, updates=1, timeout=0.5, clock=clock, sleep=clock.sleep)
    assert stack.calls[-1] == "/properties/delete"


def test_summary_uses_nearest_rank_percentiles():
    rows = [{"update_http_ms": float(v), "worker_lag_ms": float(10 * v)} for v in range(1, 21)]
    s = bench.summarize(rows)
    assert s["updates"] == 20 and s["update_http_ms"]["p50"] == 10 and s["update_http_ms"]["p95"] == 19
    assert s["worker_lag_ms"]["max"] == 200


def test_output_inside_the_repository_is_refused(monkeypatch):
    monkeypatch.setenv("PERF_HOST_TOKEN", "x")
    with pytest.raises(SystemExit, match="outside"):
        bench.main(["--base", "http://127.0.0.1:1", "--out", str(SCRIPT.parent)])
