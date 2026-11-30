from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.events.publisher import KafkaEventPublisher
from app.main import create_ai_app
from fakes import FakeKafka, MemoryTaskStore
from fastapi.testclient import TestClient
from platform_kit import TransientError
from platform_kit.producer import ValidatingProducer
from test_requests import SETTINGS, bearer
from test_why_not import TASK, listing, stored_rows, world

T0 = datetime(2027, 1, 1, 12, 0, tzinfo=UTC)


class Data:
    def __init__(self, pool, features):
        self.pool, self.features = pool, features
        self.down = False

    def get_pool(self, pool_id):
        if self.down:
            raise RuntimeError("mongo is down")
        return self.pool if pool_id == self.pool["pool_id"] else None

    def get_features(self, property_ids):
        return [self.features[item] for item in property_ids if item in self.features]


class Lookup:
    def __init__(self):
        self.listings = {"p-outside": listing(capacity=1)}
        self.booked = {"p-outside"}
        self.down = False
        self.calls = []

    def get(self, property_id):
        if self.down:
            raise TransientError("property-service unavailable")
        return self.listings.get(property_id)

    def is_available(self, property_id, check_in, check_out):
        self.calls.append((property_id, check_in.isoformat(), check_out.isoformat()))
        return property_id not in self.booked


def client_for(with_final=True, with_data=True, with_lookup=True):
    pool, features = world()
    store = MemoryTaskStore()
    store.rows[TASK["task_id"]] = {
        **TASK,
        "guest_id": "guest-1",
        "idempotency_key": "why-not-key-1",
        "pool_id": pool["pool_id"],
        "state": "AWAITING_APPROVAL",
    }
    rows = stored_rows(pool, features)
    for seq, row in enumerate(rows, start=1):
        if row["event_type"] == "ai.results.final" and not with_final:
            continue
        store.stored.append({
            **row,
            "seq": seq,
            "task_id": TASK["task_id"],
            "trace_id": TASK["trace_id"],
            "round": 0 if row["event_type"].endswith("opinion") else None,
            "timestamp": T0 + timedelta(seconds=seq),
        })
    data = Data(pool, features) if with_data else None
    publisher = KafkaEventPublisher(ValidatingProducer("unused", "ai-service", producer=FakeKafka()))
    lookup = Lookup() if with_lookup else None
    app = create_ai_app(publisher, SETTINGS, store, lambda _row: None, debate_data=data, property_lookup=lookup)
    client = TestClient(app, raise_server_exceptions=False)
    client.lookup = lookup
    return client, data


def url(property_id, task_id=TASK["task_id"]):
    return f"/ai/tasks/{task_id}/why-not/{property_id}"


def test_owner_gets_the_grounded_answer():
    client, _ = client_for()
    response = client.get(url("p-close"), headers=bearer())
    assert response.status_code == 200
    body = response.json()["data"]
    assert body["status"] == "OUTSCORED"
    assert body["recommended_property_id"] == "p-best"
    assert body["flipping_changes"][0]["change"] == "nightly_price"
    assert body["flipping_changes"][0]["to"] == 97.0
    assert body["recomputed"]["matches_stored"] is True
    assert body["explanation_text"].endswith("It would rank first if its nightly price were $97.00 instead of $115.00.")


def test_filtered_property_is_explained_over_http():
    client, _ = client_for()
    body = client.get(url("p-far"), headers=bearer()).json()["data"]
    assert body["status"] == "FILTERED_OUT"
    assert body["constraints"] == [{"constraint": "city", "requested": "San Jose", "property_value": "Fresno"}]


def test_unknown_property_is_not_found():
    client, _ = client_for()
    response = client.get(url("p-nowhere"), headers=bearer())
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "PROPERTY_NOT_FOUND"


def test_listing_left_out_by_the_search_is_explained_over_http():
    client, _ = client_for()
    response = client.get(url("p-outside"), headers=bearer())
    assert response.status_code == 200
    body = response.json()["data"]
    assert body["status"] == "EXCLUDED_BY_SEARCH"
    assert [item["constraint"] for item in body["constraints"]] == ["guests", "dates"]
    assert client.lookup.calls == [("p-outside", "2027-03-10", "2027-03-13")]


def test_property_service_down_is_unavailable_for_outside_listings():
    client, _ = client_for()
    client.lookup.down = True
    response = client.get(url("p-outside"), headers=bearer())
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "DEPENDENCY_UNAVAILABLE"
    assert client.get(url("p-close"), headers=bearer()).status_code == 200


def test_missing_property_lookup_is_unavailable_only_for_outside_listings():
    client, _ = client_for(with_lookup=False)
    response = client.get(url("p-outside"), headers=bearer())
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "DEPENDENCY_UNAVAILABLE"
    assert client.get(url("p-close"), headers=bearer()).status_code == 200


def test_unknown_task_is_not_found():
    client, _ = client_for()
    response = client.get(url("p-close", "task-unknown"), headers=bearer())
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "TASK_NOT_FOUND"


def test_result_not_ready_is_a_conflict():
    client, _ = client_for(with_final=False)
    response = client.get(url("p-close"), headers=bearer())
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "RESULT_NOT_READY"


def test_another_guest_cannot_ask_about_this_task():
    client, _ = client_for()
    response = client.get(url("p-close"), headers=bearer("guest-2"))
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_OWNER"


def test_hosts_and_anonymous_callers_are_refused():
    client, _ = client_for()
    assert client.get(url("p-close")).status_code == 401
    assert client.get(url("p-close"), headers=bearer("host-1", "host")).status_code == 403


def test_invalid_property_id_is_rejected():
    client, _ = client_for()
    response = client.get(url("p.close"), headers=bearer())
    assert response.status_code == 422


def test_data_store_down_is_unavailable():
    client, data = client_for()
    data.down = True
    response = client.get(url("p-close"), headers=bearer())
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "DATABASE_UNAVAILABLE"


def test_missing_data_reader_is_unavailable():
    client, _ = client_for(with_data=False)
    response = client.get(url("p-close"), headers=bearer())
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "DEPENDENCY_UNAVAILABLE"
