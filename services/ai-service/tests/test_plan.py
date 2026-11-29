"""US-34 part 2 tests: the plan (REQ-AI-16): gating, deviations recorded in changes[], and the Mongo store.

The plan logic is pure and tested without Docker. The store checks run on real MongoDB and skip if it is not reachable.
"""
from __future__ import annotations

import os
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from app.harness import plan as P
from app.harness.plan_store import MongoPlanStore, PlanConflict

T0 = datetime(2026, 11, 24, 12, 0, tzinfo=UTC)


def at(n):
    return T0 + timedelta(seconds=n)


def run_to(plan, last, partial_at=None):
    """Start and finish steps 1..last in order."""
    for n in range(1, last + 1):
        P.start(plan, n, at(n))
        P.complete(plan, n, at(n), partial="2 of 3 agents" if n == partial_at else None)


def test_a_new_plan_has_the_seven_steps_all_pending_and_only_step_1_may_start():
    plan = P.new_plan("task-1", "trace-aaaa1111")
    assert [s["step_id"] for s in plan["steps"]] == list(range(1, 8)) and {s["status"] for s in plan["steps"]} == {"PENDING"}
    assert plan["plan_id"].startswith("plan-") and plan["trace_id"] == "trace-aaaa1111" and plan["changes"] == []
    assert P.ready_steps(plan) == [1]
    assert [s["agent"] for s in plan["steps"]][:4] == ["parser", "parser", "matcher+risk+value", "chair"]


def test_a_step_cannot_start_before_what_it_depends_on_is_done():
    plan = P.new_plan("task-1", "trace-aaaa1111")
    with pytest.raises(P.StepNotReady) as e:
        P.start(plan, 3, at(0))
    assert e.value.waiting_on == [2]
    P.start(plan, 1, at(1))
    assert P.ready_steps(plan) == []  # step 1 is running, step 2 still waits
    with pytest.raises(P.StepNotReady):
        P.start(plan, 2, at(2))
    P.complete(plan, 1, at(3))
    assert P.ready_steps(plan) == [2]


def test_a_step_cannot_be_started_twice_or_completed_without_running():
    plan = P.new_plan("task-1", "trace-aaaa1111")
    P.start(plan, 1, at(1))
    with pytest.raises(P.StepNotReady):
        P.start(plan, 1, at(2))
    with pytest.raises(ValueError):
        P.complete(plan, 2, at(2))
    with pytest.raises(ValueError):
        P.fail(plan, 2, "x", at(2))


def test_running_every_step_in_order_completes_the_plan_with_no_changes():
    plan = P.new_plan("task-1", "trace-aaaa1111")
    run_to(plan, 7)
    assert plan["status"] == "COMPLETED" and plan["changes"] == [] and P.ready_steps(plan) == []


def test_finishing_the_rankings_with_two_of_three_agents_is_recorded_as_a_change():
    plan = P.new_plan("task-1", "trace-aaaa1111")
    run_to(plan, 3, partial_at=3)
    assert [(c["step_id"], c["change"], c["reason"]) for c in plan["changes"]] == [(3, "COMPLETED_PARTIAL", "2 of 3 agents")]
    assert P.step(plan, 3)["status"] == "DONE" and P.ready_steps(plan) == [4]


def test_a_failed_step_is_retried_once_then_a_second_failure_stops_the_plan_safely():
    plan = P.new_plan("task-1", "trace-aaaa1111")
    P.start(plan, 1, at(1))
    assert P.fail(plan, 1, "parser crashed", at(2)) == "RETRY" and P.step(plan, 1)["status"] == "PENDING"
    assert P.ready_steps(plan) == [1]
    P.start(plan, 1, at(3))
    assert P.fail(plan, 1, "parser crashed again", at(4)) == "STOP"
    assert plan["status"] == "STOPPED" and P.step(plan, 1)["status"] == "FAILED"
    assert [c["change"] for c in plan["changes"]] == ["RETRY", "SAFE_STOP"]
    assert plan["changes"][1]["reason"] == "parser crashed again"
    assert P.ready_steps(plan) == []  # nothing after a safe stop
    with pytest.raises(P.StepNotReady):
        P.start(plan, 2, at(5))


def test_a_skippable_step_is_skipped_with_its_reason_and_the_plan_goes_on():
    plan = P.new_plan("task-1", "trace-aaaa1111", retries=0)
    run_to(plan, 4)
    P.start(plan, 5, at(5))
    assert P.fail(plan, 5, "no votes arrived in time", at(6)) == "SKIP"
    assert P.step(plan, 5)["status"] == "SKIPPED" and plan["status"] == "ACTIVE" and P.ready_steps(plan) == [6]
    assert plan["changes"][-1] == {"at": P.iso(at(6)), "step_id": 5, "change": "SKIPPED_AFTER_FAILURE",
                                   "reason": "no votes arrived in time"}
    run_to_end = [6, 7]
    for n in run_to_end:
        P.start(plan, n, at(10 + n))
        P.complete(plan, n, at(10 + n))
    assert plan["status"] == "COMPLETED"


def test_a_step_that_must_not_be_skipped_stops_the_plan_with_no_retries_left():
    plan = P.new_plan("task-1", "trace-aaaa1111", retries=0)
    run_to(plan, 5)
    P.start(plan, 6, at(7))
    assert P.fail(plan, 6, "availability service down", at(8)) == "STOP" and plan["status"] == "STOPPED"


def test_steps_after_an_empty_candidate_pool_are_skipped_in_dependency_order():
    plan = P.new_plan("task-1", "trace-aaaa1111")
    run_to(plan, 2)

    for step_id in range(3, 8):
        P.skip(plan, step_id, "no candidates", at(step_id))

    assert plan["status"] == "COMPLETED"
    assert [s["status"] for s in plan["steps"]] == ["DONE", "DONE"] + ["SKIPPED"] * 5


def test_the_summary_is_what_the_task_api_shows():
    plan = P.new_plan("task-1", "trace-aaaa1111")
    s = P.summary(plan)
    assert set(s) == {"plan_id", "status", "steps", "changes"} and set(s["steps"][0]) == {
        "step_id", "name", "agent", "input_ref", "expected_output", "status"}


# ------------------------------------------------------------------ real MongoDB
@pytest.fixture
def mongo():
    from pymongo import MongoClient

    try:
        url = os.getenv("MONGO_URL", "mongodb://127.0.0.1:27018")
        client = MongoClient(url, serverSelectionTimeoutMS=1500, tz_aware=True)
        client.admin.command("ping")
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"MongoDB not reachable: {exc}")
    db = client["plan_test"]
    store = MongoPlanStore(db)
    store.ensure_indexes()
    task_id = f"task-{uuid.uuid4().hex[:8]}"
    db["ai_tasks"].insert_one({"task_id": task_id, "guest_id": "guest-1", "state": "WAITING"})
    yield store, db, task_id
    db["ai_plans"].delete_many({"task_id": task_id})
    db["ai_tasks"].delete_many({"task_id": task_id})


def test_a_saved_plan_is_read_back_by_trace_and_its_summary_lands_on_the_task(mongo):
    store, db, task_id = mongo
    plan = P.new_plan(task_id, f"trace-{uuid.uuid4().hex[:12]}")
    store.save(plan)
    P.start(plan, 1, at(1))
    P.complete(plan, 1, at(2))
    store.save(plan)
    back = store.get_by_trace(plan["trace_id"])
    assert back["version"] == 2 and back["steps"][0]["status"] == "DONE" and "_id" not in back
    task = db["ai_tasks"].find_one({"task_id": task_id})
    assert task["plan_id"] == plan["plan_id"] and task["plan"]["steps"][0]["status"] == "DONE"


def test_two_writers_cannot_both_save_from_the_same_version(mongo):
    store, _, task_id = mongo
    plan = P.new_plan(task_id, f"trace-{uuid.uuid4().hex[:12]}")
    store.save(plan)
    mine, theirs = store.get_by_trace(plan["trace_id"]), store.get_by_trace(plan["trace_id"])
    P.start(mine, 1, at(1))
    store.save(mine)
    P.start(theirs, 1, at(2))
    with pytest.raises(PlanConflict):
        store.save(theirs)
    assert store.get_by_trace(plan["trace_id"])["steps"][0]["started_at"] == P.iso(at(1))
    with pytest.raises(PlanConflict):
        store.save(P.new_plan(task_id, plan["trace_id"]) | {"plan_id": plan["plan_id"]})  # a "new" plan with a taken id
