"""US-36 tests: POST /ai/tasks/{id}/approve and /reject (REQ-AI-15). Fakes for Kafka and Mongo."""
from __future__ import annotations

import pytest

pytest.importorskip("fastapi")

from app.events.publisher import KafkaEventPublisher  # noqa: E402
from app.main import create_ai_app  # noqa: E402
from fakes import FakeKafka, MemoryApprovalStore, MemoryTaskStore  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from platform_kit.producer import ValidatingProducer  # noqa: E402
from test_requests import SETTINGS, TEXT, bearer  # noqa: E402
from test_results_stream import add  # noqa: E402


def make(state="AWAITING_APPROVAL", recommended="property-0001"):
    kafka, store, approvals, steps = FakeKafka(), MemoryTaskStore(), MemoryApprovalStore(), []
    publisher = KafkaEventPublisher(ValidatingProducer("unused", "ai-service", producer=kafka))
    client = TestClient(create_ai_app(publisher, SETTINGS, store, steps.append, approvals), raise_server_exceptions=False)
    ask = client.post("/ai/requests", json={"request_text": TEXT}, headers={"Idempotency-Key": "ask-key-0001", **bearer()})
    tid = ask.json()["data"]["task_id"]
    kafka.sent.clear()
    store.rows[tid]["state"] = state
    add(store, tid, 1, "ai.results.final", 1, recommended_property_id=recommended, outcome="CONSENSUS")
    return client, kafka, approvals, tid


def decide(client, tid, what="approve", key="decide-key-1", headers=None, **body):
    return client.post(f"/ai/tasks/{tid}/{what}", json=body, headers={"Idempotency-Key": key, **(headers or bearer())})


def test_approving_as_is_publishes_one_approval_event_for_the_recommended_property():
    client, kafka, approvals, tid = make()
    r = decide(client, tid)
    d = r.json()["data"]
    assert r.status_code == 200 and d["decision"] == "APPROVED_AS_IS" and d["approval_id"].startswith("approval-")
    [(topic, env, key)] = kafka.sent
    assert (topic, env["event_type"], key) == ("ai.results", "ai.results.approval", env["trace_id"])
    assert env["payload"] == {"task_id": tid, "approval_id": d["approval_id"], "decision": "APPROVED_AS_IS",
                              "recommended_property_id": "property-0001", "decided_by": "guest-1"}
    assert approvals.rows[tid]["published"] is True


def test_editing_keeps_the_edited_text_and_the_reason_for_the_edit():
    client, kafka, _, tid = make()
    d = decide(client, tid, edited_text="Same place but a ground-floor room", note="I cannot climb stairs").json()["data"]
    p = kafka.sent[0][1]["payload"]
    assert d["decision"] == "EDITED" and p["edited_text"].startswith("Same place") and p["reason"] == "I cannot climb stairs"


def test_rejecting_needs_a_reason_category_and_publishes_rejected():
    client, kafka, _, tid = make()
    assert decide(client, tid, "reject").status_code == 422
    assert decide(client, tid, "reject", reason_category="MEH").status_code == 422
    assert kafka.sent == []
    d = decide(client, tid, "reject", reason_category="MISSED_CONSTRAINT", reason="no parking").json()["data"]
    p = kafka.sent[0][1]["payload"]
    assert d["decision"] == "REJECTED" and p["reason_category"] == "MISSED_CONSTRAINT" and p["reason"] == "no parking"


def test_the_same_key_and_body_repeats_the_answer_without_a_second_event():
    client, kafka, _, tid = make()
    a, b = decide(client, tid), decide(client, tid)
    assert a.json()["data"] == b.json()["data"] and len(kafka.sent) == 1


def test_a_second_decision_with_another_key_is_409_even_if_it_asks_for_something_different():
    client, kafka, _, tid = make()
    decide(client, tid)
    other = decide(client, tid, "reject", key="decide-key-3", reason_category="OTHER")
    for r in (decide(client, tid, key="decide-key-2"), other):
        assert r.status_code == 409 and r.json()["error"]["code"] == "INVALID_STATE_TRANSITION"
    assert decide(client, tid, "reject", reason_category="OTHER").json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"
    assert len(kafka.sent) == 1


@pytest.mark.parametrize("state", ["WAITING", "PLANNING", "IN_DEBATE", "COMPLETED", "FAILED", "TIMED_OUT"])
def test_only_a_task_awaiting_approval_can_be_decided(state):
    client, kafka, _, tid = make(state)
    r = decide(client, tid)
    assert r.status_code == 409 and r.json()["error"]["code"] == "INVALID_STATE_TRANSITION" and kafka.sent == []


def test_a_no_match_result_has_nothing_to_approve_or_reject():
    client, kafka, _, tid = make(recommended=None)
    assert decide(client, tid).status_code == 409
    assert decide(client, tid, "reject", reason_category="OTHER").status_code == 409
    assert kafka.sent == []


def test_an_outage_is_503_and_a_retry_with_the_same_key_publishes_the_stored_decision():
    client, kafka, approvals, tid = make()
    kafka.fail = True
    r = decide(client, tid)
    assert r.status_code == 503 and approvals.rows[tid]["published"] is False
    kafka.fail = False
    again = decide(client, tid)
    assert again.status_code == 200 and again.json()["data"]["approval_id"] == approvals.rows[tid]["approval_id"]
    assert len(kafka.sent) == 1 and approvals.rows[tid]["published"] is True


def test_only_the_owning_guest_may_decide_and_a_key_is_required():
    client, kafka, _, tid = make()
    assert decide(client, tid, headers=bearer("guest-2")).json()["error"]["code"] == "NOT_OWNER"
    assert decide(client, tid, headers=bearer(role="host")).status_code == 403
    assert client.post(f"/ai/tasks/{tid}/approve", json={}).status_code == 401
    assert client.post(f"/ai/tasks/{tid}/approve", json={}, headers=bearer()).status_code == 422
    assert decide(client, "task-nope").status_code == 404 and decide(client, tid, bogus=1).status_code == 422
    assert kafka.sent == []
