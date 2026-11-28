"""US-23 through the REAL broker: a booking event published to Kafka reaches a WebSocket client through the gateway's own
consumer. Needs `make up && make topics`; skipped (and CI fails on that skip) when Kafka or a topic is missing.

    .venv/bin/python -m pytest services/realtime-gateway/tests/test_kafka_live.py -v -s
"""

import os
import time
from contextlib import ExitStack
from datetime import UTC, datetime

import pytest
from app.main import Settings, create_gateway_app
from fastapi.testclient import TestClient
from platform_kit import ValidatingProducer
from test_live_booking import SECRET, availability, booking, heard, join

BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "127.0.0.1:9092")
EVENTS = 30


@pytest.fixture(scope="module")
def live_gateway():
    from confluent_kafka.admin import AdminClient

    try:
        topics = AdminClient({"bootstrap.servers": BOOTSTRAP}).list_topics(timeout=4).topics
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"Kafka not reachable: {exc}")
    for topic in ("booking.approved", "availability.updated"):
        if topic not in topics:
            pytest.skip(f"topic {topic} missing: run `make topics`")
    app = create_gateway_app(settings=Settings(jwt_secret=SECRET, kafka_bootstrap=BOOTSTRAP))
    with TestClient(app) as client, ExitStack() as sockets:
        client.sockets = sockets
        for _ in range(40):  # the consumer has joined its group and is reading from the end
            if client.get("/ready").status_code == 200:
                break
            time.sleep(0.5)
        else:
            pytest.fail("the gateway's Kafka consumer did not become ready within 20 s")
        yield client


def milliseconds_since(timestamp: str) -> float:
    return (datetime.now(UTC) - datetime.fromisoformat(timestamp.replace("Z", "+00:00"))).total_seconds() * 1000


def test_booking_and_availability_events_on_real_kafka_reach_the_right_sockets_within_two_seconds(live_gateway):
    run = f"{int(time.time())}"  # fresh ids, so nothing is mistaken for a duplicate of an earlier run
    guest = join(live_gateway, "guest-1", "guest")
    host = join(live_gateway, "host-1", "host")
    watcher = join(live_gateway, "guest-2", "guest", "property:prop-1")
    producer = ValidatingProducer(BOOTSTRAP, "us23-test")
    to_guest, to_host, to_watcher = [], [], []
    for number in range(EVENTS):
        approved = booking("booking.approved", reservation_id=f"res-{run}-{number}")
        producer.publish("booking.approved", approved, flush=True)
        for socket, bucket in ((guest, to_guest), (host, to_host)):
            frame = heard(socket)
            assert frame["type"] == "booking.status" and frame["data"]["status"] == "CONFIRMED"
            assert frame["data"]["reservation_id"] == f"res-{run}-{number}"
            bucket.append(milliseconds_since(frame["event_ts"]))
        taken = availability(availability_version=number)
        taken["idempotency_key"] = f"availability-{run}-{number}"
        producer.publish("availability.updated", taken, flush=True)
        frame = heard(watcher)
        assert frame["type"] == "availability.changed" and frame["data"]["availability_version"] == number
        to_watcher.append(milliseconds_since(frame["event_ts"]))
    for name, samples in (
        ("booking.status to the guest", to_guest),
        ("booking.status to the host", to_host),
        ("availability.changed to a watcher", to_watcher),
    ):
        samples.sort()
        p50, p95 = samples[len(samples) // 2], samples[int(len(samples) * 0.95) - 1]
        print(f"{name}: {len(samples)} events, p50={p50:.0f} ms, p95={p95:.0f} ms, max={samples[-1]:.0f} ms")
        assert p95 < 2000, f"{name}: p95 {p95:.0f} ms is over the 2 s requirement (REQ-RT-01)"
