"""US-33 part 4 tests: GET /ai/results, GET /ai/tasks/{id}/messages and WS /ai/tasks/{id}/stream (REQ-AI-01, REQ-AI-14)."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

pytest.importorskip("fastapi")

from app.config import Settings  # noqa: E402
from app.events.publisher import KafkaEventPublisher  # noqa: E402
from app.main import create_ai_app  # noqa: E402
from fakes import FakeKafka, MemoryTaskStore  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from platform_kit.producer import ValidatingProducer  # noqa: E402
from starlette.websockets import WebSocketDisconnect  # noqa: E402
from test_requests import SETTINGS, TEXT, bearer  # noqa: E402

T0 = datetime(2026, 11, 24, 12, 0, tzinfo=UTC)
FAST = Settings(jwt_secret=SETTINGS.jwt_secret, ws_poll_seconds=0.02, ws_ping_seconds=0.15)


def token(sub="guest-1", role="guest"):
    return bearer(sub, role)["Authorization"].split()[1]


def make():
    store = MemoryTaskStore()
    publisher = KafkaEventPublisher(ValidatingProducer("unused", "ai-service", producer=FakeKafka()))
    client = TestClient(create_ai_app(publisher, FAST, store, lambda _r: None), raise_server_exceptions=False)
    r = client.post("/ai/requests", json={"request_text": TEXT}, headers={"Idempotency-Key": "stream-key-1", **bearer()})
    task_id = r.json()["data"]["task_id"]
    store.rows[task_id]["state_history"] = [{"state": "WAITING", "at": "2026-11-24T11:00:00Z"}]  # before every message
    return client, store, task_id


def add(store, task_id, seq, event_type, minute, **payload):
    topic = ".".join(event_type.split(".")[:3 if event_type.startswith("debate") else 2])
    kind = event_type.rsplit(".", 1)[-1]
    round_ = {"opinion": 0, "challenge": 1, "vote": 2}.get(kind) if event_type.startswith("debate") else None
    store.stored.append({
        "seq": seq, "task_id": task_id, "trace_id": "trace-aaaa1111", "topic": topic, "event_type": event_type,
        "producer": "agent-x", "round": round_, "timestamp": T0 + timedelta(minutes=minute),
        "payload": {"task_id": task_id, **payload},
    })


def url(task_id, tok=None):
    return f"/ai/tasks/{task_id}/stream?token={tok or token()}"


# ------------------------------------------------------------------ results
def test_results_are_409_until_the_chair_has_decided_then_carry_final_explanation_and_approval():
    client, store, tid = make()
    assert client.get(f"/ai/results/{tid}", headers=bearer()).json()["error"]["code"] == "RESULT_NOT_READY"
    add(store, tid, 1, "ai.results.final", 1, outcome="CONSENSUS")
    d = client.get(f"/ai/results/{tid}", headers=bearer()).json()["data"]
    assert d["final"]["outcome"] == "CONSENSUS" and d["explanation"] is None and d["approval"] is None
    add(store, tid, 2, "ai.results.explained", 2, explanation_text="because")
    add(store, tid, 3, "ai.results.approval", 3, decision="EDITED")
    d = client.get(f"/ai/results/{tid}", headers=bearer()).json()["data"]
    assert d["explanation"]["explanation_text"] == "because" and d["approval"]["decision"] == "EDITED"


def test_results_and_messages_are_for_the_owner_only():
    client, _, tid = make()
    for path in (f"/ai/results/{tid}", f"/ai/tasks/{tid}/messages"):
        assert client.get(path, headers=bearer("guest-2")).json()["error"]["code"] == "NOT_OWNER"
        assert client.get(path, headers=bearer(role="host")).status_code == 403 and client.get(path).status_code == 401
    assert client.get("/ai/results/task-nope", headers=bearer()).json()["error"]["code"] == "TASK_NOT_FOUND"
    assert client.get("/ai/tasks/task-nope/messages", headers=bearer()).status_code == 404


# ------------------------------------------------------------------ messages
def test_messages_come_back_in_time_order_not_recording_order_and_can_be_filtered_by_round():
    client, store, tid = make()
    add(store, tid, 1, "debate.round.1.challenge", 5, challenge_id="c1")  # recorded first, sent later
    add(store, tid, 2, "debate.round.0.opinion", 1, agent="matcher")
    add(store, tid, 3, "debate.round.2.vote", 9, agent="risk")
    body = client.get(f"/ai/tasks/{tid}/messages", headers=bearer()).json()["data"]
    assert body["count"] == 3 and [m["event_type"] for m in body["messages"]] == [
        "debate.round.0.opinion", "debate.round.1.challenge", "debate.round.2.vote"]
    assert body["messages"][0]["agent"] == "matcher" and body["messages"][0]["type"] == "debate_message"
    only = client.get(f"/ai/tasks/{tid}/messages?round=1", headers=bearer()).json()["data"]["messages"]
    assert [m["event_type"] for m in only] == ["debate.round.1.challenge"]
    assert client.get(f"/ai/tasks/{tid}/messages?round=3", headers=bearer()).status_code == 422


# ------------------------------------------------------------------ WebSocket
def test_on_connect_everything_stored_is_replayed_in_time_order_marked_replay():
    client, store, tid = make()
    add(store, tid, 1, "debate.round.1.challenge", 5, challenge_id="c1")
    add(store, tid, 2, "debate.round.0.opinion", 1, agent="matcher")
    add(store, tid, 3, "ai.results.final", 9, outcome="CONSENSUS")
    with client.websocket_connect(url(tid)) as ws:
        got = [ws.receive_json() for _ in range(4)]
    assert [m.get("event_type") or m["state"] for m in got] == [
        "WAITING", "debate.round.0.opinion", "debate.round.1.challenge", "ai.results.final"]
    assert all(m["replay"] is True for m in got)
    assert [m["type"] for m in got] == ["state_change", "debate_message", "debate_message", "final"]


def test_a_message_recorded_after_connecting_is_pushed_live_once_and_pings_arrive():
    client, store, tid = make()
    with client.websocket_connect(url(tid)) as ws:
        assert ws.receive_json()["type"] == "state_change"
        add(store, tid, 1, "debate.round.0.opinion", 1, agent="risk")
        store.rows[tid]["state_history"].append({"state": "IN_DEBATE", "at": "2026-11-24T12:01:00Z", "reason": "r"})
        seen = []
        while len(seen) < 3:
            m = ws.receive_json()
            seen.append(m)
        types = [m["type"] for m in seen]
        assert "debate_message" in types and "state_change" in types and "ping" in types
        live = [m for m in seen if m["type"] != "ping"]
        assert all(m["replay"] is False for m in live)
        assert [m["seq"] for m in seen if m["type"] == "debate_message"] == [1]


@pytest.mark.parametrize("who, code", [("junk", 4401), ("host", 4401), ("other", 4404), ("unknown", 4404)])
def test_a_bad_token_is_closed_4401_and_someone_elses_or_an_unknown_task_4404(who, code):
    client, _, tid = make()
    target = "task-nope" if who == "unknown" else tid
    tok = {"junk": "junk", "host": token("host-1", "host"), "other": token("guest-2"), "unknown": None}[who]
    with client.websocket_connect(url(target, tok)) as ws, pytest.raises(WebSocketDisconnect) as closed:
        ws.receive_json()
    assert closed.value.code == code


def test_a_store_failure_tells_the_client_and_closes_so_it_can_reconnect():
    client, store, tid = make()
    with client.websocket_connect(url(tid)) as ws:
        ws.receive_json()
        store.down = True
        assert ws.receive_json() == {"type": "error", "message": "stream interrupted"}
