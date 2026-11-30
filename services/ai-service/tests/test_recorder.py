from __future__ import annotations

import os
import uuid
from datetime import UTC, datetime

import pytest

pytest.importorskip("fastapi")

from app.recorder.handler import Recorder  # noqa: E402
from app.recorder.store import MongoRecorderStore  # noqa: E402
from event_contracts import sample_envelope  # noqa: E402
from fakes import MemoryRecorderStore  # noqa: E402
from platform_kit import PermanentError  # noqa: E402

T0 = datetime(2026, 11, 24, 12, 0, tzinfo=UTC)


class Msg:
    def __init__(self, n):
        self.n = n

    topic = lambda self: "ai.requests"  # noqa: E731
    partition = lambda self: 0  # noqa: E731
    offset = lambda self: self.n  # noqa: E731


def new_task():
    return {"task_id": f"task-{uuid.uuid4().hex[:10]}", "state": "WAITING", "published": True,
            "state_history": [{"state": "WAITING", "at": "x"}]}


@pytest.fixture(params=["memory", "mongo"])
def rig(request):
    task = new_task()
    if request.param == "memory":
        store = MemoryRecorderStore({task["task_id"]: task})
        yield Recorder(store), store, task["task_id"], lambda: store.tasks[task["task_id"]], lambda: store.messages
        return
    from pymongo import MongoClient

    try:
        url = os.getenv("MONGO_URL", "mongodb://127.0.0.1:27018")
        db = MongoClient(url, serverSelectionTimeoutMS=1500, tz_aware=True)["rec_test"]
        db.client.admin.command("ping")
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"MongoDB not reachable: {exc}")
    store = MongoRecorderStore(db)
    store.ensure_indexes()
    db["ai_tasks"].insert_one(dict(task))
    yield (Recorder(store), store, task["task_id"], lambda: db["ai_tasks"].find_one({"task_id": task["task_id"]}),
           lambda: list(db["debate_messages"].find({"task_id": task["task_id"]}).sort("seq")))
    db["ai_tasks"].delete_many({"task_id": task["task_id"]})
    db["debate_messages"].delete_many({"task_id": task["task_id"]})


def env(event_type, task_id, key=None, minute=0, **payload):
    e = sample_envelope(event_type, idempotency_key=key or f"{event_type}-{task_id}-{payload.get('agent', '')}{minute}")
    e["payload"] = {**e["payload"], "task_id": task_id, **payload}
    e["timestamp"] = T0.replace(minute=minute).isoformat().replace("+00:00", "Z")
    return e


def feed(recorder, task_id, steps):
    for n, (event_type, payload) in enumerate(steps):
        recorder.handle(env(event_type, task_id, minute=n, **payload), Msg(n))


def test_a_whole_debate_walks_the_task_forward_and_fills_in_what_the_api_shows(rig):
    rec, _, tid, task, messages = rig
    feed(rec, tid, [
        ("ai.requests.created", {}), ("ai.requests.parsed", {"warnings": ["Please include a destination city."]}),
        ("debate.round.0.opinion", {"agent": "matcher"}),
        ("debate.round.0.opinion", {"agent": "risk"}), ("debate.round.1.challenge", {"challenge_id": "c1"}),
        ("debate.round.1.challenge", {"challenge_id": "c2"}), ("debate.round.2.vote", {"agent": "matcher"}),
        ("ai.results.final", {"missing_agents": ["value"]}),
        ("ai.results.explained", {"generated_by": {"method": "template"}}),
        ("ai.results.approval", {"decision": "APPROVED_AS_IS"}),
    ])
    t = task()
    assert [h["state"] for h in t["state_history"]] == ["WAITING", "PLANNING", "IN_DEBATE", "AWAITING_APPROVAL", "COMPLETED"]
    assert t["state"] == "COMPLETED" and t["round"] == 2 and (t["challenges_count"], t["votes_count"]) == (2, 1)
    assert t["agents"]["parser"]["status"] == "COMPLETED" and t["agents"]["matcher"]["top1"]
    assert t["warnings"] == ["Please include a destination city."]
    assert t["agents"]["risk"]["status"] == "COMPLETED" and t["agents"]["value"]["status"] == "TIMED_OUT"
    assert t["agents"]["chair"]["status"] == "COMPLETED"
    assert t["agents"]["explainer"] == {"status": "COMPLETED", "published_at": "2026-11-24T12:08:00.000Z",
                                        "method": "template"}
    assert t["missing_agents"] == ["value"] and t["result_message_id"] and t["requirements"] is not None
    assert [m["seq"] for m in messages()] == list(range(1, 11))


def test_the_explainer_status_records_the_method_and_tolerates_a_missing_one(rig):
    rec, _, tid, task, _ = rig
    feed(rec, tid, [("ai.results.explained", {"generated_by": {"method": "llm", "model": "qwen3:8b"}})])
    assert task()["agents"]["explainer"]["status"] == "COMPLETED" and task()["agents"]["explainer"]["method"] == "llm"
    rec.handle(env("ai.results.explained", tid, key="explained-again", minute=5, generated_by=None), Msg(5))
    assert task()["agents"]["explainer"]["method"] is None


def test_a_redelivered_message_changes_nothing(rig):
    rec, _, tid, task, messages = rig
    steps = [("ai.requests.parsed", {}), ("debate.round.1.challenge", {"challenge_id": "c1"})]
    feed(rec, tid, steps)
    before = (len(messages()), len(task()["state_history"]), task()["challenges_count"])
    feed(rec, tid, steps)
    assert (len(messages()), len(task()["state_history"]), task()["challenges_count"]) == before == (2, 3, 1)


def test_a_late_message_never_moves_the_task_or_the_round_backwards(rig):
    rec, _, tid, task, _ = rig
    feed(rec, tid, [("ai.results.final", {"missing_agents": []}), ("debate.round.0.opinion", {"agent": "matcher"}),
                    ("ai.requests.parsed", {})])
    assert task()["state"] == "AWAITING_APPROVAL"
    assert [h["state"] for h in task()["state_history"]] == ["WAITING", "AWAITING_APPROVAL"]
    feed(rec, tid, [("debate.round.2.vote", {"agent": "risk"})])
    rec.handle(env("debate.round.0.opinion", tid, key="late", agent="value"), Msg(9))
    assert task()["round"] == 2


def test_a_message_for_an_unknown_task_is_kept_without_error():
    store = MemoryRecorderStore()
    Recorder(store).handle(env("debate.round.0.opinion", "task-unknown", agent="risk"), Msg(0))
    assert len(store.messages) == 1 and store.messages[0]["seq"] is None


def test_a_message_with_no_task_id_is_a_permanent_error_so_it_goes_to_the_dlq():
    e = env("ai.requests.created", "x")
    del e["payload"]["task_id"]
    with pytest.raises(PermanentError):
        Recorder(MemoryRecorderStore()).handle(e, Msg(0))
