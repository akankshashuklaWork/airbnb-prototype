"""US-33 part 1 against REAL Kafka and REAL MongoDB. Skipped when either is not reachable.

    docker compose up -d --wait kafka   and   MONGO_PORT=27018 docker compose up -d --wait mongo   (and `make topics` once)
"""
from __future__ import annotations

import json
import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest

pytest.importorskip("pymongo")
ck = pytest.importorskip("confluent_kafka")

from app.config import Settings  # noqa: E402
from app.events.publisher import KafkaEventPublisher  # noqa: E402
from app.main import create_ai_app  # noqa: E402
from app.store.tasks import MongoTaskStore  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from platform_kit.producer import ValidatingProducer  # noqa: E402
from test_requests import SETTINGS, TEXT, bearer  # noqa: E402

BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "127.0.0.1:9092")
REAL = Settings(jwt_secret=SETTINGS.jwt_secret, kafka_bootstrap=BOOTSTRAP,
                mongo_url=os.getenv("MONGO_URL", "mongodb://127.0.0.1:27018"), mongo_timeout_ms=1500)


@pytest.fixture
def stack():
    from confluent_kafka.admin import AdminClient

    try:
        topics = AdminClient({"bootstrap.servers": BOOTSTRAP}).list_topics(timeout=3).topics
        store = MongoTaskStore.connect(REAL)
        store.tasks.database.client.admin.command("ping")
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"Kafka or MongoDB not reachable: {exc}")
    if "ai.requests" not in topics:
        pytest.skip("topics missing: run `make topics`")
    store.ensure_indexes()
    guest = f"guest-it{uuid.uuid4().hex[:10]}"
    publisher = KafkaEventPublisher(ValidatingProducer(BOOTSTRAP, "ai-service-test"))
    app = create_ai_app(publisher, REAL, store, lambda _r: None)
    yield guest, store, app
    store.tasks.delete_many({"guest_id": guest})


def test_ten_parallel_requests_with_one_key_make_exactly_one_task_and_the_event_lands_on_the_broker(stack):
    guest, store, app = stack
    probe = ck.Consumer({"bootstrap.servers": BOOTSTRAP, "group.id": f"probe-{guest}", "auto.offset.reset": "latest",
                         "enable.auto.commit": False})
    joined = []
    probe.subscribe(["ai.requests"], on_assign=lambda c, p: joined.append(p))
    deadline = time.monotonic() + 20
    while not joined and time.monotonic() < deadline:
        probe.poll(0.3)
    assert joined, "probe never joined"

    def call(_):
        return TestClient(app).post("/ai/requests", json={"request_text": TEXT},
                                    headers={"Idempotency-Key": "parallel-key-1", **bearer(guest)})

    with ThreadPoolExecutor(10) as pool:
        replies = list(pool.map(call, range(10)))
    assert {r.status_code for r in replies} == {202}
    assert len({r.json()["data"]["task_id"] for r in replies}) == 1
    task_id = replies[0].json()["data"]["task_id"]
    assert store.tasks.count_documents({"guest_id": guest}) == 1
    mine = []
    while time.monotonic() < deadline + 20:
        m = probe.poll(1)
        if m is not None and not m.error() and json.loads(m.value())["payload"]["guest_id"] == guest:
            mine.append(json.loads(m.value()))
        if mine and time.monotonic() > deadline - 10:
            break
    probe.close()
    assert mine and {e["payload"]["task_id"] for e in mine} == {task_id}
    assert {e["idempotency_key"] for e in mine} == {f"ai.requests.created-{task_id}"}  # any duplicate share one key
    row = store.get(task_id)
    assert row["state"] == "WAITING" and row["published"] is True and "_id" not in row


def test_a_task_is_read_back_from_real_mongo_by_its_owner_only(stack):
    guest, store, app = stack
    client = TestClient(app)
    task_id = client.post("/ai/requests", json={"request_text": TEXT},
                          headers={"Idempotency-Key": "read-back-key-1", **bearer(guest)}).json()["data"]["task_id"]
    assert client.get(f"/ai/tasks/{task_id}", headers=bearer(guest)).json()["data"]["state"] == "WAITING"
    assert client.get(f"/ai/tasks/{task_id}", headers=bearer("guest-someone-else")).status_code == 403
