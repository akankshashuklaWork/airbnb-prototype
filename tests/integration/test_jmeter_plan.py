"""The JMeter search plan (tests/performance/jmeter) against a tiny local server, no database needed.

It checks the plan and its Groovy validator do what cache_compare.py relies on: a good answer is recorded with its cache
metadata and a stable digest, and each kind of bad answer (wrong strategy for the mode, X-Cache that disagrees with the
body, a result that changes between requests) is a failed sample. Skips when JMeter or a JDK is not installed.

    RUN_INTEGRATION=1 python -m pytest tests/integration/test_jmeter_plan.py -v
"""
from __future__ import annotations

import itertools
import json
import os
import shutil
import subprocess
import sys
import threading
from argparse import Namespace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "performance"))
import cache_compare as cc  # noqa: E402

pytestmark = [pytest.mark.integration,
              pytest.mark.skipif(os.getenv("RUN_INTEGRATION") != "1", reason="set RUN_INTEGRATION=1")]
ENV = cc.jmeter_environment()
HAVE_JMETER = bool(shutil.which("jmeter")) and bool(shutil.which("java", path=ENV["PATH"])) and \
    subprocess.run(["java", "-version"], env=ENV, capture_output=True).returncode == 0
BODIES = cc.workloads("2027-06-01")


class Server:
    """Answers POST /properties/search; `behaviour` picks which kind of (bad) answer to give."""

    def __init__(self, behaviour: str):
        self.behaviour, self.counter = behaviour, itertools.count()
        server = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"  # keep connections open as a real service does; closing each one made JMeter
            # open tens of thousands of sockets in a few seconds and run out of local ports (BindException)

            def log_message(self, *args):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
                n = next(server.counter)
                cache, strategy, header = "BYPASS", "mysql_indexed", "BYPASS"
                if server.behaviour == "hit_on_uncached":
                    cache, strategy, header = "HIT", "cached", "HIT"
                if server.behaviour == "header_disagrees":
                    header = "HIT"
                total = 1 + (n if server.behaviour == "changing_result" else 0)
                payload = json.dumps({
                    "data": [{"property_id": "p-" + str(len(body))}],
                    "page": {"page": 1, "page_size": 20, "total": total},
                    "meta": {"cache": cache, "strategy": strategy, "took_ms": n},
                    "trace_id": f"trace-{n}",
                }).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("X-Cache", header)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.httpd.server_address[1]

    def __enter__(self):
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *exc):
        self.httpd.shutdown()


def run(tmp_path: Path, behaviour: str, mode: str = "uncached"):
    # JMeter and its Groovy validator start slowly on a busy CI machine, so the window is generous and the checks below
    # ask for "several samples" rather than a rate.
    args = Namespace(jmeter="jmeter", seconds=6, timeout=5.0)
    with Server(behaviour) as server:
        command, jtl, env = cc.start_jmeter(f"http://127.0.0.1:{server.port}", mode, 2, args, tmp_path, BODIES)
        done = subprocess.run(command, env=env, capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stdout + done.stderr
    return cc.jtl_rows(jtl, {})


@pytest.mark.skipif(not HAVE_JMETER, reason="JMeter and a JDK are not installed")
def test_good_answers_are_recorded_with_cache_metadata_and_one_digest_per_workload(tmp_path):
    rows, elapsed = run(tmp_path, "good")
    assert len(rows) >= 10 and elapsed >= 2.5, (len(rows), elapsed)
    assert {r["workload"] for r in rows} == {"1", "2", "3", "4", "5"}  # every user cycles through all five searches
    assert all(r["error"] == "" and r["status"] == "200" for r in rows), [r for r in rows if r["error"]][:3]
    assert {(r["cache"], r["strategy"]) for r in rows} == {("BYPASS", "mysql_indexed")}
    summary = cc.summarize(rows, elapsed)
    assert summary["errors"] == 0 and summary["BYPASS"] == len(rows) and summary["hit_ratio"] is None


@pytest.mark.skipif(not HAVE_JMETER, reason="JMeter and a JDK are not installed")
@pytest.mark.parametrize("behaviour, message", [
    ("hit_on_uncached", "uncached endpoint did not prove BYPASS/mysql_indexed"),
    ("header_disagrees", "cache metadata missing or X-Cache disagrees"),
])
def test_wrong_cache_behaviour_fails_every_sample(tmp_path, behaviour, message):
    rows, _ = run(tmp_path, behaviour)
    assert rows and all(r["error"] == message for r in rows), {r["error"] for r in rows}


@pytest.mark.skipif(not HAVE_JMETER, reason="JMeter and a JDK are not installed")
def test_a_result_that_changes_between_requests_is_flagged(tmp_path):
    rows, _ = run(tmp_path, "changing_result")
    assert len(rows) >= 12, len(rows)  # two users, five searches: enough to see one search answered twice
    assert any(r["error"] == "result changed for the same workload/dataset" for r in rows)


def test_properties_file_refuses_values_it_cannot_write_safely():
    with pytest.raises(cc.BenchmarkError):
        cc.properties_text({"body1": "a\nb"})
    assert cc.properties_text({"threads": 2, "mode": "cached"}) == "threads=2\nmode=cached\n"
