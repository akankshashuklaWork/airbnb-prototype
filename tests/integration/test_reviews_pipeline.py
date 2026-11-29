"""Real HTTP/Mongo/Kafka/MySQL review journey; isolated rows, database and consumer group."""

import importlib.util
import json
import os
import socket
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import httpx
import jwt
import pymysql
import pytest
from confluent_kafka import Consumer
from platform_kit import Outcome, StepLogger
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[2]
pytestmark = [pytest.mark.integration, pytest.mark.skipif(os.getenv("RUN_INTEGRATION") != "1", reason="set RUN_INTEGRATION=1")]


def connect(database):
    owner = database.removesuffix("_db")
    return pymysql.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"), port=int(os.getenv("MYSQL_PORT", "3307")),
        user=f"{owner}_svc", password=os.getenv(f"{owner.upper()}_DB_PASSWORD", f"dev_{owner}_pw"),
        database=database, autocommit=True,
    )


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture
def running_reviews(tmp_path):
    run = uuid4().hex
    ids = {name: f"{name}-{run}" for name in ("property", "reservation", "guest", "host")}
    mongo = MongoClient(os.getenv("MONGO_URL", "mongodb://127.0.0.1:27017"), serverSelectionTimeoutMS=2000)
    mongo.admin.command("ping")
    db_name = "test_review_pipeline_" + run
    group = "review-pipeline-" + run
    processes, logs = [], []
    ports = {name: port() for name in ("booking", "property", "review")}
    urls = {name: f"http://127.0.0.1:{value}" for name, value in ports.items()}
    env = os.environ | {
        "JWT_SECRET": "review-pipeline-test-" + run, "MONGO_DB": db_name,
        "MONGO_URL": os.getenv("MONGO_URL", "mongodb://127.0.0.1:27017"),
        "BOOKING_URL": urls["booking"], "PROPERTY_URL": urls["property"],
        "PROPERTY_SERVICE_URL": urls["property"], "REVIEW_URL": urls["review"],
        "PYTHONPATH": os.pathsep.join(str(ROOT / p) for p in
                                     ("shared/platform/src", "shared/event-contracts/src", "shared/api-contract/src")),
    }
    try:
        with connect("property_db") as conn, conn.cursor() as cur:
            cur.execute(
                "INSERT INTO properties (property_id,host_id,title,description,property_type,address_line,city,state,"
                "capacity,bedrooms,bathrooms,nightly_price) VALUES (%s,%s,'Review pipeline stay','Test stay',"
                "'ROOM','1 Test St','Test','CA',2,1,1,100)", (ids["property"], ids["host"]),
            )
        today = datetime.now(UTC).date()
        with connect("booking_db") as conn, conn.cursor() as cur:
            cur.execute(
                "INSERT INTO reservations (reservation_id,property_id,guest_id,host_id,check_in,check_out,guest_count,"
                "price_breakdown,status,idempotency_key,trace_id) VALUES (%s,%s,%s,%s,%s,%s,1,%s,'CONFIRMED',%s,%s)",
                (ids["reservation"], ids["property"], ids["guest"], ids["host"], today - timedelta(days=2),
                 today - timedelta(days=1), json.dumps({"total": 100}), run, run),
            )
        for name in ports:
            log = (tmp_path / f"{name}.log").open("w")
            logs.append(log)
            target = "app.main:create_review_app" if name == "review" else "app.main:app"
            args = [sys.executable, "-m", "uvicorn", target, "--port", str(ports[name]), "--log-level", "warning"]
            if name == "review":
                args.append("--factory")
            process = subprocess.Popen(args, cwd=ROOT / "services" / f"{name}-service", env=env, stdout=log, stderr=log)
            processes.append(process)
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                assert process.poll() is None, (tmp_path / f"{name}.log").read_text()
                try:
                    if httpx.get(urls[name] + "/ready", timeout=1).is_success:
                        break
                except httpx.TransportError:
                    pass
                time.sleep(0.1)
            else:
                pytest.fail(f"{name} did not become ready")

        def token(role):
            return {"Authorization": "Bearer " + jwt.encode({
                "sub": ids[role], "role": role, "iat": int(time.time()), "exp": int(time.time()) + 300,
            }, env["JWT_SECRET"], algorithm="HS256")}

        yield ids, urls, token, group
    finally:
        for process in processes:
            process.terminate()
        for process in processes:
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        for log in logs:
            log.close()
        with connect("booking_db") as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM reservations WHERE reservation_id=%s", (ids["reservation"],))
        with connect("property_db") as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM processed_events WHERE consumer_group=%s", (group,))
            cur.execute("DELETE FROM properties WHERE property_id=%s", (ids["property"],))
        mongo.drop_database(db_name)
        mongo.close()


def test_review_reply_prompt_and_rating_through_real_pipeline(running_reviews):
    ids, urls, token, group = running_reviews
    spec = importlib.util.spec_from_file_location("pipeline_rating", ROOT / "workers/property-worker/property_rating.py")
    worker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(worker)
    processor = worker.build_processor(
        worker.connect, worker.HTTPSummaryReader(urls["review"]), lambda *_: pytest.fail("Unexpected dead-letter"),
        group=group, step_logger=StepLogger("pipeline", sink=lambda _: None),
    )
    consumer = Consumer({"bootstrap.servers": os.getenv("KAFKA_BOOTSTRAP", "127.0.0.1:9092"), "group.id": group,
                         "auto.offset.reset": "latest", "enable.auto.commit": False})
    try:
        consumer.subscribe(["review.created"])
        deadline = time.monotonic() + 10
        while not consumer.assignment() and time.monotonic() < deadline:
            consumer.poll(0.1)
        assert consumer.assignment()
        with httpx.Client(timeout=5) as http:
            def post(service, path, body, role=None):
                return http.post(urls[service] + path, json=body, headers=token(role) if role else {})

            before = post("booking", "/bookings/byGuest", {"guest_id": ids["guest"]}, "guest")
            assert before.status_code == 200 and before.json()["data"][0]["review_prompt"] is True
            started = time.monotonic()
            submitted = post("review", "/reviews/create", {
                "reservation_id": ids["reservation"], "rating": 4, "review_text": "A quiet, comfortable stay.",
            }, "guest")
            assert submitted.status_code == 201, submitted.text
            review = submitted.json()["data"]
            message = None
            while time.monotonic() - started < 5:
                candidate = consumer.poll(0.05)
                if candidate and not candidate.error() and json.loads(candidate.value())["payload"].get("review_id") == review["review_id"]:
                    message = candidate
                    break
            assert message is not None, "Review must reach the real broker within five seconds"
            assert message.key().decode() == ids["property"]
            assert processor.process(message) == Outcome.PROCESSED
            elapsed = time.monotonic() - started
            assert elapsed < 5, f"Rating update took {elapsed:.3f}s"
            consumer.commit(message=message, asynchronous=False)
            assert processor.process(message) == Outcome.DUPLICATE_SKIPPED
            listing = post("property", "/properties/get", {"property_id": ids["property"]}).json()["data"]
            assert listing["rating"] == 4 and listing["review_count"] == 1
            after = post("booking", "/bookings/byGuest", {"guest_id": ids["guest"]}, "guest").json()["data"]
            assert after[0]["review_prompt"] is False
            reply = post("review", "/reviews/respond", {"review_id": review["review_id"], "response_text": "Thank you!"}, "host")
            assert reply.status_code == 200, reply.text
            public = post("review", "/reviews/byProperty", {"property_id": ids["property"]}).json()
            assert public["summary"] == {"count": 1, "average": 4}
            assert public["data"][0]["response_text"] == "Thank you!"
            print(f"Real review HTTP -> Mongo -> Kafka -> property MySQL rating: {elapsed:.3f}s; replay unchanged")
    finally:
        consumer.close()
