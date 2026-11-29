"""Real activity HTTP/Kafka/Mongo/MySQL journey, with individually owned fixtures.

RUN_INTEGRATION=1 pytest tests/integration/test_activity_pipeline.py -v -s
For browser checks, run this file with --serve --output-dir /absolute/external/path.
SIGTERM closes its services and removes only its UUID rows and Mongo database.
"""
from __future__ import annotations

import argparse
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import httpx
import jwt
import pymysql
import pytest
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = Path.home() / "code/agent_outputs/airbnb-remaining-stories/verification/activity"
pytestmark = [pytest.mark.integration, pytest.mark.skipif(os.getenv("RUN_INTEGRATION") != "1", reason="set RUN_INTEGRATION=1")]


def connect(database):
    owner = database.removesuffix("_db")
    return pymysql.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"), port=int(os.getenv("MYSQL_PORT", "3307")),
        user=f"{owner}_svc", password=os.getenv(f"{owner.upper()}_DB_PASSWORD", f"dev_{owner}_pw"),
        database=database, autocommit=True, cursorclass=pymysql.cursors.DictCursor,
    )


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class ActivityStack:
    def __init__(self, output):
        self.run = uuid4().hex
        self.output = Path(output)
        self.output.mkdir(parents=True, exist_ok=True)
        self.ids = {f"{kind}{n}": f"{kind}-{n}-{self.run}" for kind in ("property", "guest", "host", "reservation")
                    for n in (1, 2)}
        self.ids["cancelled"] = "reservation-c-" + self.run
        self.ports = {name: free_port() for name in ("property", "booking", "review", "analytics", "gateway")}
        self.urls = {name: f"http://127.0.0.1:{port}" for name, port in self.ports.items()}
        self.database = "test_activity_pipeline_" + self.run
        self.groups = {name: f"activity-{name}-{self.run}" for name in ("logger", "booking")}
        self.secret = "activity-test-" + self.run
        self.mongo = MongoClient(os.getenv("MONGO_URL", "mongodb://127.0.0.1:27017"),
                                 serverSelectionTimeoutMS=2000, tz_aware=True)
        self.processes, self.logs = {}, []
        self.today = datetime.now(UTC).date()
        self.env = os.environ | {
            "JWT_SECRET": self.secret, "MONGO_DB": self.database,
            "MONGO_URL": os.getenv("MONGO_URL", "mongodb://127.0.0.1:27017"),
            "BOOKING_URL": self.urls["booking"], "BOOKING_BASE_URL": self.urls["booking"],
            "PROPERTY_URL": self.urls["property"], "PROPERTY_BASE_URL": self.urls["property"],
            "PROPERTY_SERVICE_URL": self.urls["property"], "REVIEW_URL": self.urls["review"],
            "REDIS_URL": os.getenv("ACTIVITY_REDIS_URL", os.getenv("REDIS_URL", "redis://127.0.0.1:6380/0")),
            "ALLOWED_ORIGINS": "http://127.0.0.1:5278",
            "ACTIVITY_IDS": json.dumps(self.ids), "ACTIVITY_GROUPS": json.dumps(self.groups),
            "PYTHONPATH": os.pathsep.join(str(ROOT / path) for path in
                                         ("shared/platform/src", "shared/event-contracts/src", "shared/api-contract/src")),
        }

    def token(self, account):
        role = account.rstrip("12")
        return jwt.encode({"sub": self.ids[account], "role": role, "iat": int(time.time()),
                           "exp": int(time.time()) + 7200}, self.secret, algorithm="HS256")

    def headers(self, account):
        return {"Authorization": "Bearer " + self.token(account)}

    def post(self, service, path, body, account=None, **headers):
        response = httpx.post(self.urls[service] + path, json=body, timeout=5,
                              headers=(self.headers(account) if account else {}) | headers)
        assert response.is_success, (path, response.status_code, response.text)
        return response.json()["data"]

    def dashboard(self, account, days=7):
        role = account.rstrip("12")
        response = httpx.get(self.urls["analytics"] + f"/analytics/{role}/dashboard",
                             params={f"{role}_id": self.ids[account], "days": days},
                             headers=self.headers(account), timeout=5)
        assert response.status_code == 200, response.text
        return response.json()["data"]

    def start(self, name, args, service):
        log = (self.output / f"{name}.log").open("w")
        self.logs.append(log)
        self.processes[name] = subprocess.Popen([sys.executable, *args], cwd=ROOT / "services" / service,
                                                env=self.env, stdout=log, stderr=log)

    def wait_ready(self, name, predicate):
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline:
            assert self.processes[name].poll() is None, (self.output / f"{name}.log").read_text()
            try:
                if predicate():
                    return
            except httpx.TransportError:
                pass
            time.sleep(0.1)
        raise AssertionError(f"{name} did not become ready: {(self.output / f'{name}.log').read_text()}")

    def seed(self):
        self.mongo.admin.command("ping")
        for n in (1, 2):
            with connect("property_db") as conn, conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO properties (property_id,host_id,title,description,property_type,address_line,city,state,"
                    "capacity,bedrooms,bathrooms,nightly_price,status) VALUES (%s,%s,%s,'Activity integration stay',"
                    "'ROOM','1 Test St','San Jose','CA',2,1,1,%s,'ACTIVE')",
                    (self.ids[f"property{n}"], self.ids[f"host{n}"], f"Activity fixture {n}", n * 100),
                )
            with connect("booking_db") as conn, conn.cursor() as cur:
                for cancelled in ([False] if n == 1 else [False, True]):
                    rid = self.ids["cancelled" if cancelled else f"reservation{n}"]
                    cur.execute(
                        "INSERT INTO reservations (reservation_id,property_id,guest_id,host_id,check_in,check_out,"
                        "guest_count,price_breakdown,status,cancelled_by,idempotency_key,trace_id) "
                        "VALUES (%s,%s,%s,%s,%s,%s,1,%s,%s,%s,%s,%s)",
                        (rid, self.ids[f"property{n}"], self.ids[f"guest{n}"], self.ids[f"host{n}"],
                         self.today - timedelta(days=n + 1), self.today - timedelta(days=1),
                         json.dumps({"nightly_price": n * 100, "total": n * n * 100}),
                         "CANCELLED" if cancelled else "CONFIRMED", "guest" if cancelled else None, rid, self.run),
                    )

    def launch(self):
        for name in self.ports:
            target = {"review": "app.main:create_review_app", "analytics": "app.main:create_analytics_app",
                      "gateway": "app.main:create_gateway_app"}.get(name, "app.main:app")
            args = ["-m", "uvicorn", target, "--port", str(self.ports[name]), "--log-level", "warning"]
            if name in ("review", "analytics", "gateway"):
                args.append("--factory")
            self.start(name, args, "realtime-gateway" if name == "gateway" else name + "-service")
            self.wait_ready(name, lambda name=name: httpx.get(self.urls[name] + "/ready", timeout=1).is_success)
        for name, service in (("logger", "analytics-service"), ("worker", "booking-service")):
            ready = self.output / f"{name}.ready"
            ready.unlink(missing_ok=True)
            self.start(name, [str(Path(__file__).resolve()), "--consumer", name, "--output-dir", str(self.output)], service)
            self.wait_ready(name, ready.exists)

    def populate_events(self):
        for n in (1, 2):
            for i in range(n + 1):
                self.post("analytics", "/events/ingest", {"event_type": "property.viewed",
                          "payload": {"property_id": self.ids[f"property{n}"], "host_id": self.ids[f"host{n}"],
                                      "city": "San Jose", "property_type": "ROOM", "source": "detail"},
                          "session_id": f"{self.run}-{n}-{i}"},
                          f"guest{n}")
            for action in (["save"] if n == 1 else ["save", "unsave", "save"]):
                self.post("property", "/properties/save", {"property_id": self.ids[f"property{n}"], "action": action},
                          f"guest{n}")
            self.post("review", "/reviews/create", {"reservation_id": self.ids[f"reservation{n}"],
                      "rating": 4 if n == 1 else 2, "review_text": "A comfortable stay for the activity integration."}, f"guest{n}")
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if all(self.mongo[self.database].event_log.count_documents({"event_type": kind}) == count
                   for kind, count in (("review.created", 2), ("property.saved", 4), ("property.viewed", 5))):
                return
            time.sleep(0.1)
        raise AssertionError("Owned save/review events did not reach the real event logger")

    def write_session(self):
        path = self.output / "private-session.json"
        data = {"run": self.run, "pid": os.getpid(), "ids": self.ids, "urls": self.urls,
                "tokens": {name: self.token(name) for name in self.ids if name.startswith(("guest", "host"))},
                "expires_at": int(time.time()) + 7200, "mongo_database": self.database, "groups": self.groups,
                "processes": {name: process.pid for name, process in self.processes.items()},
                "redis_url": self.env["REDIS_URL"]}
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as stream:
            json.dump(data, stream, indent=2)
        path.chmod(0o600)
        return path

    def close(self):
        for process in self.processes.values():
            if process.poll() is None:
                process.terminate()
        for process in self.processes.values():
            try:
                process.wait(timeout=12)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        for log in self.logs:
            log.close()
        properties = [self.ids[f"property{n}"] for n in (1, 2)]
        for database in ("booking_db", "property_db"):
            with connect(database) as conn, conn.cursor() as cur:
                cur.execute("DELETE FROM outbox_events WHERE msg_key IN (%s,%s)", properties)
                cur.execute("DELETE FROM api_idempotency WHERE actor_id IN (%s,%s,%s,%s)",
                            [self.ids[f"{role}{n}"] for role in ("guest", "host") for n in (1, 2)])
                cur.execute("DELETE FROM processed_events WHERE consumer_group=%s", (self.groups["booking"],))
                if database == "booking_db":
                    cur.execute("DELETE FROM reservations WHERE property_id IN (%s,%s)", properties)
                else:
                    cur.execute("DELETE FROM properties WHERE property_id IN (%s,%s)", properties)
        self.mongo.drop_database(self.database)
        self.mongo.close()
        (self.output / "private-session.json").unlink(missing_ok=True)


@contextmanager
def activity_stack(output):
    stack = ActivityStack(output)
    try:
        stack.seed()
        stack.launch()
        stack.populate_events()
        yield stack
    finally:
        stack.close()


@pytest.fixture
def running_activity():
    with activity_stack(Path(os.getenv("ACTIVITY_EVIDENCE_DIR", str(OUTPUT))) / uuid4().hex) as stack:
        yield stack


def test_real_account_counts_and_booking_event_snapshot_under_five_seconds(running_activity):
    stack = running_activity
    days = [(stack.today - timedelta(days=i)).isoformat() for i in range(6, -1, -1)]
    for n in (1, 2):
        guest, host = stack.dashboard(f"guest{n}"), stack.dashboard(f"host{n}")
        assert guest == {
            "bookings_by_day": [{"date": day, "count": n if day == days[-1] else 0} for day in days],
            "reservation_status_summary": {"PENDING": 0, "CONFIRMED": 1, "DECLINED": 0, "REJECTED": 0,
                                           "CANCELLED": n - 1, "EXPIRED": 0},
            "saved_activity": [{"date": day, "saved": n if day == days[-1] else 0,
                                "unsaved": n - 1 if day == days[-1] else 0} for day in days],
            "avg_match_score": None, "recommendation_approvals": {"APPROVED_AS_IS": 0, "EDITED": 0, "REJECTED": 0},
        }
        occupied = {(stack.today - timedelta(days=i)).isoformat() for i in range(2, n + 2)}
        assert host == {
            "funnel": {"views": n + 1, "saves": n, "requests": 0, "approved": 0,
                       "conversion": {"view_to_request": 0.0, "request_to_approved": None}},
            "occupancy_rate": round(n / 7, 4), "avg_nightly_price": n * 100.0,
            "revenue_trend": [{"date": day, "amount": n * 100.0 if day in occupied else 0.0} for day in days],
            "cancellations": {"count": n - 1, "rate": (n - 1) / n},
            "rating_trend": [{"date": day, "avg": (4.0 if n == 1 else 2.0) if day == days[-1] else None} for day in days],
            "response_time": {"avg_minutes": None, "p50_minutes": None},
        }
        for role in ("guest", "host"):
            url = stack.urls["analytics"] + f"/analytics/{role}/dashboard?{role}_id={stack.ids[f'{role}{n}']}"
            assert httpx.get(url, timeout=5).status_code == 401
            for other in (f"{role}{3 - n}", f"{'host' if role == 'guest' else 'guest'}{n}"):
                response = httpx.get(url, headers=stack.headers(other), timeout=5)
                assert response.status_code == 403 and response.json()["error"]["code"] == "NOT_OWNER"

    # Complete a real dashboard poll first; the next scheduled one is one second later.
    assert stack.dashboard("guest1")["reservation_status_summary"]["PENDING"] == 0
    started = time.monotonic()
    booking = stack.post("booking", "/bookings/request", {
        "property_id": stack.ids["property1"], "check_in": (stack.today + timedelta(days=10)).isoformat(),
        "check_out": (stack.today + timedelta(days=12)).isoformat(), "guest_count": 1,
    }, "guest1", **{"Idempotency-Key": "activity-" + stack.run})
    while time.monotonic() - started < 5:
        time.sleep(max(0, 1 - (time.monotonic() - started) % 1))
        guest, host = stack.dashboard("guest1"), stack.dashboard("host1")
        if guest["reservation_status_summary"]["PENDING"] == 1 and host["funnel"]["requests"] == 1:
            break
    elapsed = time.monotonic() - started
    assert elapsed < 5, f"Booking snapshot/event refresh took {elapsed:.3f}s"
    assert guest["bookings_by_day"][-1]["count"] == 2
    assert stack.dashboard("guest2")["bookings_by_day"][-1]["count"] == 2
    assert stack.dashboard("host2")["funnel"]["requests"] == 0
    event = stack.mongo[stack.database].event_log.find_one({"event_type": "booking.requested",
                                                           "payload.reservation_id": booking["reservation_id"]})
    assert event and event["topic"] == "booking.requested" and not event["malformed"]
    assert event["payload"]["guest_id"] == stack.ids["guest1"]
    # Only this fixture's booking service is stopped; missing snapshots must not turn into empty success.
    stack.processes["booking"].terminate()
    stack.processes["booking"].wait(timeout=10)
    for role in ("guest", "host"):
        url = stack.urls["analytics"] + f"/analytics/{role}/dashboard?{role}_id={stack.ids[f'{role}1']}"
        unavailable = httpx.get(url, headers=stack.headers(f"{role}1"), timeout=5)
        assert unavailable.status_code == 503
        assert unavailable.json()["error"]["code"] == "DEPENDENCY_UNAVAILABLE"
        assert "data" not in unavailable.json()
        assert httpx.get(url, headers=stack.headers(f"{role}2"), timeout=5).status_code == 403
    evidence = {"booking_update_seconds": elapsed, "reservation_id": booking["reservation_id"],
                "topic": event["topic"], "partition": event["partition"], "offset": event["offset"],
                "independent_accounts": 2, "snapshot": guest, "host_funnel": host["funnel"],
                "booking_outage": {"own_dashboard_status": 503, "foreign_dashboard_status": 403}}
    (stack.output / "result.json").write_text(json.dumps(evidence, indent=2))
    print(f"Real HTTP -> Kafka -> booking MySQL and event_log Mongo -> analytics HTTP: {elapsed:.3f}s; "
          f"two exact account calculations and self-only authorization passed. Evidence: {stack.output}")


def run_consumer(name, output):
    """Exercise production processors, restricting mutation to this fixture's property IDs."""
    sys.path.insert(0, os.getcwd())
    from platform_kit import ConsumerRunner, ValidatingProducer

    ids, groups = json.loads(os.environ["ACTIVITY_IDS"]), json.loads(os.environ["ACTIVITY_GROUPS"])
    properties = {ids[f"property{n}"] for n in (1, 2)}
    stop = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    bootstrap = os.getenv("KAFKA_BOOTSTRAP", "127.0.0.1:9092")
    mongo, relay_thread = None, None
    if name == "logger":
        from app.logger.event_log import EventLogWriter, ensure_indexes

        mongo = MongoClient(os.environ["MONGO_URL"])
        collection = mongo[os.environ["MONGO_DB"]].event_log
        ensure_indexes(collection)
        delegate = EventLogWriter(collection)
        topics = ["property.viewed", "property.saved", "review.created", "booking.requested", "booking.approved",
                  "booking.declined", "booking.cancelled"]
        group = groups["logger"]
    else:
        from app.config import load_settings
        from app.worker.factory import build_processor

        delegate = build_processor(load_settings(), group=groups["booking"])
        topics, group = ["booking.requested"], groups["booking"]
        producer = ValidatingProducer(bootstrap, "activity-fixture-relay")

        def relay_owned():
            while not stop.is_set():
                for database in ("property_db", "booking_db"):
                    with connect(database) as conn, conn.cursor() as cur:
                        cur.execute("SELECT id,topic,msg_key,envelope FROM outbox_events WHERE published_at IS NULL "
                                    "AND msg_key IN (%s,%s) ORDER BY id", sorted(properties))
                        for row in cur.fetchall():
                            producer.publish(row["topic"], json.loads(row["envelope"]), key=row["msg_key"], flush=True)
                            cur.execute("UPDATE outbox_events SET published_at=UTC_TIMESTAMP(3) WHERE id=%s", (row["id"],))
                stop.wait(0.05)

        relay_thread = threading.Thread(target=relay_owned, daemon=True)
        relay_thread.start()

    class Owned:
        def process(self, message):
            try:
                payload = json.loads(message.value()).get("payload", {})
            except (ValueError, AttributeError):
                return
            if payload.get("property_id") in properties:
                return delegate.process(message)

    runner = ConsumerRunner(bootstrap, group, topics, Owned(), auto_offset_reset="latest", poll_timeout=0.05)
    try:
        runner.wait_for_assignment()
        (output / f"{name}.ready").write_text("ready\n")
        runner.run(stop.is_set)
    finally:
        stop.set()
        runner.close()
        if relay_thread:
            relay_thread.join(timeout=10)
        if mongo:
            mongo.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve", action="store_true")
    parser.add_argument("--consumer", choices=("logger", "worker"))
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.consumer:
        run_consumer(args.consumer, args.output_dir)
    elif args.serve:
        stopped = threading.Event()
        for signum in (signal.SIGTERM, signal.SIGINT):
            signal.signal(signum, lambda *_: stopped.set())
        with activity_stack(args.output_dir) as fixture:
            print(f"Ready: {fixture.write_session()}", flush=True)
            while not stopped.wait(0.5):
                assert all(process.poll() is None for process in fixture.processes.values()), "Owned service exited"
    else:
        parser.error("choose --serve or --consumer")
