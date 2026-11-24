"""US-34 part 4 tests: whole-task TIMED_OUT and FAILED (REQ-AI-16/18). Every check runs on memory AND real MongoDB."""
from __future__ import annotations

import os
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from app.harness import plan as P
from app.harness.runner import CLOSED
from app.harness.watchdog import OPEN, MongoWatchdogStore, Watchdog
from app.recorder.store import MongoRecorderStore

NOW = datetime(2026, 11, 24, 12, 0, tzinfo=UTC)


class MemoryWatchdogStore:
    def __init__(self):
        self.tasks, self.plans = {}, []

    def overdue(self, cutoff):
        return [dict(t) for t in self.tasks.values() if t["state"] in OPEN and t["created_datetime"] < cutoff]

    def stopped(self):
        return [(dict(self.tasks[p["task_id"]]), p) for p in self.plans
                if p["status"] == "STOPPED" and self.tasks[p["task_id"]]["state"] in OPEN]

    def close(self, task_id, state, at, reason, fields):
        t = self.tasks[task_id]
        if t["state"] not in OPEN:
            return False
        for path, value in fields.items():
            node = t
            for part in path.split(".")[:-1]:
                node = node.setdefault(part, {})
            node[path.split(".")[-1]] = value
        t.update(state=state)
        t["state_history"].append({"state": state, "at": P.iso(at), "reason": reason})
        return True


@pytest.fixture(params=["memory", "mongo"])
def rig(request):
    made = []

    def new_task(state="IN_DEBATE", age=100, agents=None):
        task = {"task_id": f"task-{uuid.uuid4().hex[:8]}", "state": state, "created_datetime": NOW - timedelta(seconds=age),
                "state_history": [{"state": "WAITING", "at": "x"}], "agents": agents or {}}
        made.append(task)
        return task

    if request.param == "memory":
        store = MemoryWatchdogStore()
        yield (store, new_task, lambda t: store.tasks.setdefault(t["task_id"], t), lambda t: store.tasks[t["task_id"]],
               lambda plan: store.plans.append(plan))
        return
    from pymongo import MongoClient

    try:
        url = os.getenv("MONGO_URL", "mongodb://127.0.0.1:27018")
        client = MongoClient(url, serverSelectionTimeoutMS=1500, tz_aware=True)
        client.admin.command("ping")
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"MongoDB not reachable: {exc}")
    db = client["watchdog_test"]
    store = MongoWatchdogStore(db)
    yield store, new_task, lambda t: db["ai_tasks"].insert_one(dict(t)), \
        lambda t: db["ai_tasks"].find_one({"task_id": t["task_id"]}), lambda plan: db["ai_plans"].insert_one(dict(plan))
    db["ai_tasks"].delete_many({"task_id": {"$in": [t["task_id"] for t in made]}})
    db["ai_plans"].delete_many({"task_id": {"$in": [t["task_id"] for t in made]}})


def sweep(store, timeout=60):
    return Watchdog(store, timeout, clock=lambda: NOW).sweep()


def test_an_open_task_older_than_the_deadline_is_timed_out_with_its_unfinished_agents_marked(rig):
    store, new_task, put, get, _ = rig
    stuck = new_task("IN_DEBATE", 100, {"parser": {"status": "COMPLETED"}, "matcher": {"status": "COMPLETED"}})
    put(stuck)
    assert sweep(store) == [(stuck["task_id"], "TIMED_OUT")]
    t = get(stuck)
    assert t["state"] == "TIMED_OUT" and t["state_history"][-1]["reason"] == "no result within 60s"
    assert t["agents"]["parser"]["status"] == "COMPLETED" and t["agents"]["matcher"]["status"] == "COMPLETED"
    assert t["agents"]["risk"]["status"] == "TIMED_OUT" and t["missing_agents"] == ["risk", "value", "auditor", "chair"]


@pytest.mark.parametrize("state", ["WAITING", "PLANNING", "IN_DEBATE"])
def test_every_open_state_can_time_out(rig, state):
    store, new_task, put, get, _ = rig
    t = new_task(state, 100)
    put(t)
    assert sweep(store) == [(t["task_id"], "TIMED_OUT")] and get(t)["state"] == "TIMED_OUT"


def test_a_young_task_and_tasks_waiting_for_a_human_or_already_finished_are_left_alone(rig):
    store, new_task, put, get, _ = rig
    tasks = [new_task("IN_DEBATE", 30), new_task("AWAITING_APPROVAL", 5000), new_task("COMPLETED", 5000),
             new_task("FAILED", 5000), new_task("TIMED_OUT", 5000)]
    for t in tasks:
        put(t)
    assert sweep(store) == [] and [get(t)["state"] for t in tasks] == [t["state"] for t in tasks]


def test_a_stopped_plan_fails_the_task_and_beats_a_timeout_that_is_also_due(rig):
    store, new_task, put, get, put_plan = rig
    t = new_task("IN_DEBATE", 500)
    put(t)
    plan = P.new_plan(t["task_id"], "trace-aaaa1111", retries=0)
    for n in range(1, 6):
        P.start(plan, n, NOW)
        P.complete(plan, n, NOW)
    P.start(plan, 6, NOW)
    P.fail(plan, 6, "availability service down", NOW)
    put_plan(plan)
    assert sweep(store) == [(t["task_id"], "FAILED")]
    assert get(t)["state_history"][-1]["reason"] == "plan stopped at step 6: availability service down"


def test_sweeping_again_changes_nothing(rig):
    store, new_task, put, get, _ = rig
    t = new_task("PLANNING", 100)
    put(t)
    sweep(store)
    assert sweep(store) == [] and [h["state"] for h in get(t)["state_history"]] == ["WAITING", "TIMED_OUT"]


def test_a_task_that_moved_on_a_moment_ago_is_not_closed(rig):
    store, new_task, put, get, _ = rig
    t = new_task("AWAITING_APPROVAL", 100)  # the chair finished between the check and the close
    put(t)
    assert store.close(t["task_id"], "TIMED_OUT", NOW, "late", {}) is False and get(t)["state"] == "AWAITING_APPROVAL"


def test_a_closed_task_cannot_be_moved_forward_by_the_recorder_and_the_agent_runner_drops_it():
    from pymongo import MongoClient

    try:
        url = os.getenv("MONGO_URL", "mongodb://127.0.0.1:27018")
        client = MongoClient(url, serverSelectionTimeoutMS=1500, tz_aware=True)
        client.admin.command("ping")
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"MongoDB not reachable: {exc}")
    db, tid = client["watchdog_test"], f"task-{uuid.uuid4().hex[:8]}"
    db["ai_tasks"].insert_one({"task_id": tid, "state": "TIMED_OUT", "state_history": [{"state": "TIMED_OUT"}]})
    for state in ("PLANNING", "IN_DEBATE", "AWAITING_APPROVAL", "COMPLETED"):
        MongoRecorderStore(db).advance(tid, state, NOW, "late message")
    assert db["ai_tasks"].find_one({"task_id": tid})["state"] == "TIMED_OUT" and {"TIMED_OUT", "FAILED"} <= CLOSED
    db["ai_tasks"].delete_one({"task_id": tid})
