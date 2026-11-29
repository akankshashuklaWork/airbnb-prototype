"""Benchmark claims must follow observed responses, not a requested mode or latency."""
from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

import httpx
import pytest

PERFORMANCE = Path(__file__).resolve().parents[1] / "performance"
sys.path.insert(0, str(PERFORMANCE))
SPEC = importlib.util.spec_from_file_location("cache_compare", PERFORMANCE / "cache_compare.py")
bench = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bench)


def reply(cache="BYPASS", strategy="mysql_indexed"):
    return {"data": [{"property_id": "property-a", "nightly_price": 100}],
            "page": {"page": 1, "page_size": 20, "total": 1}, "trace_id": "trace-a",
            "meta": {"cache": cache, "strategy": strategy, "took_ms": 2}}


def test_fixed_dates_keep_the_original_five_search_patterns():
    bodies = bench.workloads("2030-02-28")
    assert len(bodies) == 5
    assert bodies[0] == {"city": "San Jose"}
    assert bodies[2] == {"city": "San Jose", "check_in": "2030-02-28", "check_out": "2030-03-03", "guests": 2}
    assert bodies[4] == {"page": 3, "page_size": 20}


@pytest.mark.parametrize("payload,header,mode", [
    (reply(), "BYPASS", "cached"),
    (reply("HIT", "cached"), "MISS", "cached"),
    (reply("HIT", "mysql_indexed"), "HIT", "cached"),
    ({"data": [], "page": {}}, "HIT", "cached"),
    (reply("HIT", "cached"), "HIT", "uncached"),
])
def test_cache_claim_requires_consistent_real_metadata(payload, header, mode):
    with pytest.raises(bench.BenchmarkError):
        bench.validate_response(200, payload, header, mode)


def test_only_request_trace_and_cache_timing_are_ignored_for_result_equality():
    baseline = reply()
    cached = reply("HIT", "cached")
    cached["trace_id"] = "trace-b"
    cached["meta"]["took_ms"] = 0.1
    expected = bench.validate_response(200, baseline, "BYPASS", "uncached")
    assert bench.validate_response(200, cached, "HIT", "cached", expected) == expected
    cached["data"][0]["nightly_price"] = 101
    with pytest.raises(bench.BenchmarkError, match="result changed"):
        bench.validate_response(200, cached, "HIT", "cached", expected)


def test_non_200_and_incomplete_page_are_errors_even_with_cache_headers():
    with pytest.raises(bench.BenchmarkError, match="HTTP"):
        bench.validate_response(503, reply(), "BYPASS", "uncached")
    payload = reply()
    del payload["page"]["total"]
    with pytest.raises(bench.BenchmarkError, match="shape"):
        bench.validate_response(200, payload, "BYPASS", "uncached")


def test_percentiles_throughput_errors_and_hit_ratio_come_from_raw_rows():
    rows = [{"latency_ms": n, "error": "timeout" if n == 5 else "",
             "cache": status} for n, status in enumerate(["HIT", "MISS", "HIT", "BYPASS", ""], 1)]
    summary = bench.summarize(rows, 2)
    assert summary["requests"] == 5
    assert summary["errors"] == 1
    assert summary["error_rate"] == 0.2
    assert summary["rps"] == 2.5
    assert summary["p50_ms"] == 3
    assert summary["p95_ms"] == 5
    assert summary["p99_ms"] == 5
    assert summary["hit_ratio"] == pytest.approx(2 / 3)
    assert bench.summarize([{"latency_ms": 2, "error": "", "cache": "BYPASS"}], 1)["hit_ratio"] is None


def test_invalid_response_cannot_count_as_cache_hit():
    result = bench.summarize([{"latency_ms": 1, "error": "result changed", "cache": "HIT"}], 1)
    assert result["hit_ratio"] is None


def test_comparison_refuses_changed_data_or_workload():
    base = {"workload_hash": "same", "dataset": {"sha256": "dataset", "count": 5}}
    bench.assert_comparable(base, copy.deepcopy(base))
    for key, value in (("workload_hash", "different"), ("dataset", {"sha256": "other", "count": 5})):
        changed = copy.deepcopy(base)
        changed[key] = value
        with pytest.raises(bench.BenchmarkError, match="differ"):
            bench.assert_comparable(base, changed)


def test_output_must_be_explicit_and_outside_repository(tmp_path):
    with pytest.raises(SystemExit):
        bench.parser().parse_args(["--base", "http://localhost:8002", "--check-in", "2030-02-28"])
    with pytest.raises(bench.BenchmarkError, match="outside"):
        bench.output_directory(PERFORMANCE / "results")
    assert bench.output_directory(tmp_path / "results") == tmp_path / "results"


def test_failed_invalidation_is_unavailable_not_zero():
    def fail(*args, **kwargs):
        raise bench.BenchmarkError("cache metadata missing")
    result = bench.invalidation_result(fail)
    assert result == {"status": "unavailable", "reason": "cache metadata missing", "measurements": None}


def test_process_sampling_records_interval_cpu_and_resident_memory():
    class Process:
        def cpu_percent(self, interval=None):
            return 25.0

        def memory_info(self):
            return type("Memory", (), {"rss": 1048576})()

    sample = bench.process_sample(Process(), 1.25)
    assert sample == {"elapsed_s": 1.25, "cpu_percent": 25.0, "rss_bytes": 1048576, "error": ""}


def test_stale_availability_cleans_only_the_created_fixture_and_reports_unavailable():
    import json

    mutations, searches = [], {}
    state = {"price": 101}

    def handle(request):
        body = json.loads(request.content)
        path = request.url.path
        if path == "/properties/create":
            return httpx.Response(201, json={"data": {"property_id": "property-owned-by-test"}})
        if path != "/properties/search":
            mutations.append((path, body))
            assert body["property_id"] == "property-owned-by-test"
            if path == "/properties/update":
                state["price"] = body["nightly_price"]
                searches.clear()
            return httpx.Response(201 if body.get("action") == "BLOCK" else 200,
                                  json={"data": {"availability_id": "block-owned-by-test"}})
        key = json.dumps(body, sort_keys=True)
        cache = "HIT" if searches.get(key) else "MISS"
        searches[key] = True
        payload = reply(cache, "cached" if cache == "HIT" else "mysql_indexed")
        payload["data"][0]["nightly_price"] = 100 if body["city"] == "San Jose" else state["price"]
        # Deliberately stale after BLOCK: validates the cleanup path when freshness fails.
        return httpx.Response(200, json=payload, headers={"X-Cache": cache})

    with httpx.Client(base_url="http://benchmark.test", transport=httpx.MockTransport(handle)) as client:
        result = bench.invalidation_result(lambda: bench.measure_invalidation(client, "2030-02-28", "test-token"))
    assert result["status"] == "unavailable"
    assert result["measurements"] is None
    assert "fresh MISS" in result["reason"]
    assert mutations[-2] == ("/properties/availability", {"action": "UNBLOCK", "property_id": "property-owned-by-test",
                                                         "availability_id": "block-owned-by-test"})
    assert mutations[-1] == ("/properties/delete", {"property_id": "property-owned-by-test"})


def test_cache_miss_accepts_the_merged_us15_cache_path_strategy():
    expected = bench.validate_response(200, reply(), "BYPASS", "uncached")
    assert bench.validate_response(200, reply("MISS", "cached"), "MISS", "cached", expected) == expected
    assert bench.validate_response(200, reply("MISS", "mysql_indexed"), "MISS", "cached", expected) == expected
    with pytest.raises(bench.BenchmarkError, match="strategy"):
        bench.validate_response(200, reply("MISS", "unknown"), "MISS", "cached", expected)


@pytest.mark.parametrize("cache,strategy,mode,ok", [
    ("BYPASS", "mysql_no_index", "noindex", True),
    ("BYPASS", "mysql_indexed", "noindex", False),   # forgot SEARCH_IGNORE_INDEXES=1: must not count as a no-index run
    ("HIT", "cached", "noindex", False),
    ("BYPASS", "mysql_no_index", "uncached", False),  # the indexed baseline must really be indexed
    ("BYPASS", "mysql_indexed", "uncached", True),
])
def test_no_index_mode_is_proven_by_the_response_not_by_the_flag(cache, strategy, mode, ok):
    if ok:
        bench.validate_response(200, reply(cache, strategy), cache, mode)
    else:
        with pytest.raises(bench.BenchmarkError):
            bench.validate_response(200, reply(cache, strategy), cache, mode)


def test_every_mode_is_compared_with_the_indexed_baseline_per_load_level():
    def level(users, p50, p95, rps):
        return {"users": users, "p50_ms": p50, "p95_ms": p95, "rps": rps}

    runs = [{"mode": "uncached", "levels": [level(1, 10, 20, 100), level(5, 20, 40, 250)]},
            {"mode": "noindex", "levels": [level(1, 40, 80, 25), level(5, 80, 160, 60)]},
            {"mode": "cached", "levels": [level(1, 2, 4, 500), level(5, 4, 8, 1200)]}]
    rows = {(r["mode"], r["users"]): r for r in bench.compare(runs)}
    assert rows[("noindex", 1)]["p50_speedup"] == 0.25 and rows[("noindex", 5)]["throughput_ratio"] == 0.24
    assert rows[("cached", 1)]["p95_speedup"] == 5 and rows[("cached", 5)]["throughput_ratio"] == 4.8
    assert bench.compare(runs[:1]) == []
