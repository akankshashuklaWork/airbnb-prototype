"""The plan (REQ-AI-16, architecture 5.1): seven steps, each started only when what it depends on is finished.

A plan belongs to one task (`plan_id` <-> `trace_id`) and is never rewritten silently: every deviation from the original
(a retry, a skipped step, a step finished with fewer agents than planned, a safe stop) is appended to `changes[]`, so the
final trace shows the original plan plus what happened to it. Pure functions on a plain dict, so it is easy to test and
easy to store.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

PENDING, RUNNING, DONE, SKIPPED, FAILED = "PENDING", "RUNNING", "DONE", "SKIPPED", "FAILED"
SATISFIED = {DONE, SKIPPED}  # a step may start once everything it depends on is done or knowingly skipped

# step_id, name, agent, input, expected output, depends on, may be skipped after failing
STEPS = [
    (1, "Read dates and requirements", "parser", "request text", "structured requirements", [], False),
    (2, "Retrieve available properties (pool snapshot)", "parser", "requirements", "pool_id, 1+ properties", [1], False),
    (3, "Independent rankings", "matcher+risk+value", "pool", "3 opinions (at least 2 required)", [2], False),
    (4, "Identify disagreements", "chair", "opinions", "disagreement score, challenge list", [3], False),
    (5, "Challenges and responses and votes", "chair+agents+auditor", "challenges", "votes, responses", [4], True),
    (6, "Verify availability again", "chair", "top choice", "availability_verified_at", [5], False),
    (7, "Prepare recommendation for human approval", "chair+explainer", "tally", "final result and explanation", [6], False),
]


class StepNotReady(Exception):
    def __init__(self, step_id: int, waiting_on: list[int]):
        super().__init__(f"step {step_id} cannot start: waiting on step(s) {waiting_on}")
        self.step_id, self.waiting_on = step_id, waiting_on


def iso(at: datetime) -> str:
    return at.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def new_plan(task_id: str, trace_id: str, retries: int = 1) -> dict[str, Any]:
    steps = [{"step_id": n, "name": name, "agent": agent, "input_ref": inp, "expected_output": out, "depends_on": deps,
              "skippable": skippable, "retries_left": retries, "status": PENDING}
             for n, name, agent, inp, out, deps, skippable in STEPS]
    return {"plan_id": f"plan-{uuid.uuid4()}", "task_id": task_id, "trace_id": trace_id, "status": "ACTIVE",
            "version": 0, "steps": steps, "changes": []}


def step(plan: dict[str, Any], step_id: int) -> dict[str, Any]:
    return next(s for s in plan["steps"] if s["step_id"] == step_id)


def waiting_on(plan: dict[str, Any], step_id: int) -> list[int]:
    return [d for d in step(plan, step_id)["depends_on"] if step(plan, d)["status"] not in SATISFIED]


def ready_steps(plan: dict[str, Any]) -> list[int]:
    """Steps that may start now. Nothing is ready once the plan has been stopped."""
    if plan["status"] != "ACTIVE":
        return []
    return [s["step_id"] for s in plan["steps"] if s["status"] == PENDING and not waiting_on(plan, s["step_id"])]


def _change(plan: dict[str, Any], at: datetime, step_id: int, kind: str, reason: str) -> None:
    plan["changes"].append({"at": iso(at), "step_id": step_id, "change": kind, "reason": reason})


def start(plan: dict[str, Any], step_id: int, at: datetime) -> None:
    if step_id not in ready_steps(plan):
        raise StepNotReady(step_id, waiting_on(plan, step_id) or [step_id])
    step(plan, step_id)["status"] = RUNNING
    step(plan, step_id)["started_at"] = iso(at)


def complete(plan: dict[str, Any], step_id: int, at: datetime, partial: str | None = None) -> None:
    """Finish a running step. `partial` says it finished with less than planned (e.g. 2 of 3 agents): a recorded change."""
    s = step(plan, step_id)
    if s["status"] != RUNNING:
        raise ValueError(f"step {step_id} is {s['status']}, not RUNNING")
    s["status"], s["finished_at"] = DONE, iso(at)
    if partial:
        _change(plan, at, step_id, "COMPLETED_PARTIAL", partial)
    if all(x["status"] in SATISFIED for x in plan["steps"]):
        plan["status"] = "COMPLETED"


def fail(plan: dict[str, Any], step_id: int, error: str, at: datetime) -> str:
    """A running step failed. Retry while retries are left, else skip it if it may be skipped, else stop safely."""
    s = step(plan, step_id)
    if s["status"] != RUNNING:
        raise ValueError(f"step {step_id} is {s['status']}, not RUNNING")
    if s["retries_left"] > 0:
        s["retries_left"] -= 1
        s["status"] = PENDING
        _change(plan, at, step_id, "RETRY", error)
        return "RETRY"
    if s["skippable"]:
        s["status"], s["finished_at"] = SKIPPED, iso(at)
        _change(plan, at, step_id, "SKIPPED_AFTER_FAILURE", error)
        return "SKIP"
    s["status"], s["finished_at"], plan["status"] = FAILED, iso(at), "STOPPED"
    _change(plan, at, step_id, "SAFE_STOP", error)
    return "STOP"


def skip(plan: dict[str, Any], step_id: int, reason: str, at: datetime) -> None:
    s = step(plan, step_id)
    if s["status"] not in (PENDING, RUNNING):
        raise ValueError(f"step {step_id} is {s['status']}, not skippable")
    waiting = waiting_on(plan, step_id)
    if waiting:
        raise StepNotReady(step_id, waiting)
    s["status"], s["finished_at"] = SKIPPED, iso(at)
    _change(plan, at, step_id, "SKIPPED", reason)
    if all(x["status"] in SATISFIED for x in plan["steps"]):
        plan["status"] = "COMPLETED"


def summary(plan: dict[str, Any]) -> dict[str, Any]:
    """The `plan` object GET /ai/tasks/{id} returns."""
    keys = ("step_id", "name", "agent", "input_ref", "expected_output", "status")
    return {"plan_id": plan["plan_id"], "status": plan["status"], "steps": [{k: s[k] for k in keys} for s in plan["steps"]],
            "changes": plan["changes"]}
