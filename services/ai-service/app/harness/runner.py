"""The agent runner (ADR-010): the layer around every agent. An agent only implements `handle(message) -> outputs`.

For each incoming message the runner (1) ignores event types the agent does not consume, (2) drops messages whose trace is
unknown or already closed, (3) runs the agent, (4) for each output checks it is allowed (ActionGuard), well formed and
about this task only (check_output), and that it was not late, then (5) publishes it. A rejected output is logged and
never sent; the chair then sees the agent as missing. Used as the handler of platform_kit.MessageProcessor, which adds
dedupe, bounded retry and the dead-letter topic.
"""
from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

from event_contracts import get_registry, make_envelope
from platform_kit.steplog import StepLogger

from ..events.publisher import EventPublisher
from .guard import ActionGuard, ActionNotPermitted
from .validation import InvalidOutput, check_output

CLOSED = {"COMPLETED", "FAILED", "TIMED_OUT"}


@dataclass(frozen=True)
class Output:
    event_type: str
    payload: dict[str, Any]


@dataclass(frozen=True)
class Context:
    task: dict[str, Any]
    pool_ids: set[str]
    guard: ActionGuard  # an agent that uses a tool should call guard.check(...) first


class Agent(Protocol):
    name: str
    input_events: frozenset[str]

    def handle(self, envelope: dict[str, Any], ctx: Context) -> list[Output]: ...


class Lookup(Protocol):
    def task_by_trace(self, trace_id: str) -> dict[str, Any] | None: ...
    def pool_ids(self, pool_id: str) -> set[str]: ...


def output_idempotency_key(task_id: str, agent: str, output: Output) -> str:
    event_type, payload = output.event_type, output.payload
    if event_type == "debate.round.0.opinion":
        return f"{event_type}-{task_id}-{agent}"
    if event_type == "debate.round.1.challenge":
        return f"{event_type}-{task_id}-{payload['challenge_id']}"
    if event_type == "debate.round.2.response":
        return f"{event_type}-{task_id}-{payload['challenge_id']}"
    if event_type == "debate.round.2.vote":
        return f"{event_type}-{task_id}-{agent}"
    if event_type in {"ai.requests.parsed", "ai.results.final", "ai.results.explained"}:
        return f"{event_type}-{task_id}"
    return f"{event_type}-{task_id}-{agent}"


def pool_id_for_task(task: dict[str, Any]) -> str | None:
    chair = task.get("chair")
    return task.get("pool_id") or (chair.get("pool_id") if isinstance(chair, dict) else None)


def injected_fault(task: dict[str, Any], agent: str) -> tuple[str, float] | None:
    """`invalid:<agent>` or `delay:<agent>:<seconds>` from the request's inject_fault, if it targets this agent."""
    parts = str(task.get("options", {}).get("inject_fault", "")).split(":")
    if len(parts) >= 2 and parts[0] in ("invalid", "delay") and parts[1] == agent:
        return parts[0], float(parts[2]) if parts[0] == "delay" and len(parts) == 3 else 0.0
    return None


class AgentRunner:
    def __init__(self, agent: Agent, lookup: Lookup, publisher: EventPublisher, steps: StepLogger, *, deadline_s: float,
                 fault_injection: bool = False, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep):
        self.agent, self.lookup, self.publisher, self.steps = agent, lookup, publisher, steps
        self.deadline_s, self.fault_injection, self.clock, self.sleep = deadline_s, fault_injection, clock, sleep

    def handle(self, envelope: dict[str, Any], msg: Any = None) -> None:
        if envelope["event_type"] not in self.agent.input_events:
            return
        trace = envelope["trace_id"]
        task = self.lookup.task_by_trace(trace)
        if task is None or task["state"] in CLOSED:
            why = "unknown trace" if task is None else f"task is {task['state']}"
            return self._log(trace, envelope["event_type"], "DROPPED", why)
        # The message that announces the pool carries its id; the task row only learns it a moment later (the recorder
        # writes it), so an agent that acts at once must not depend on the row.
        pool_id = envelope["payload"].get("pool_id") or pool_id_for_task(task)
        task = {**task, "pool_id": pool_id}
        pool_ids = self.lookup.pool_ids(pool_id) if pool_id else set()
        guard = ActionGuard(self.agent.name, lambda **kw: self._log(trace, kw["action"], kw["status"]))
        started = self.clock()
        try:
            outputs = self.agent.handle(envelope, Context(task, pool_ids, guard))
        except ActionNotPermitted as exc:
            return self._log(trace, envelope["event_type"], "OUTPUT_REJECTED", str(exc))
        pool_id = pool_id_for_task(task)
        if pool_id:
            pool_ids = self.lookup.pool_ids(pool_id)
        published = []
        for out in outputs:
            if self._emit(task, pool_ids, out, started):
                published.append(out)
        self._notify_published(task, published)

    def publish_for_task(self, task: dict[str, Any], outputs: list[Output]) -> None:
        if task.get("state") in CLOSED:
            return
        latest = self.lookup.task_by_trace(task["trace_id"])
        if latest is None or latest.get("state") in CLOSED:
            return
        task = latest
        pool_id = pool_id_for_task(task)
        pool_ids = self.lookup.pool_ids(pool_id) if pool_id else set()
        started = self.clock()
        published = []
        for out in outputs:
            if self._emit(task, pool_ids, out, started):
                published.append(out)
        self._notify_published(task, published)

    def _notify_published(self, task: dict[str, Any], outputs: list[Output]) -> None:
        callback = getattr(self.agent, "outputs_published", None)
        if outputs and callback is not None:
            callback(task, outputs)

    def _emit(self, task: dict[str, Any], pool_ids: set[str], out: Output, started: float) -> bool:
        trace, name = task["trace_id"], self.agent.name
        payload = {"task_id": task["task_id"], **out.payload}  # an agent need not repeat it; a wrong one is still caught
        fault = injected_fault(task, name) if self.fault_injection else None
        if fault and fault[0] == "delay":
            self.sleep(fault[1])
        if fault and fault[0] == "invalid":
            payload["task_id"] = "task-injected-wrong"  # breaks the "belongs to this task" rule, whatever the event type
        if self.clock() - started > self.deadline_s:
            self._log(trace, out.event_type, "LATE_DROPPED", f"took longer than {self.deadline_s:g}s")
            return False
        topic = get_registry().topic_for_event_type(out.event_type)
        key = output_idempotency_key(task["task_id"], name, out)
        envelope = make_envelope(out.event_type, "ai_task", task["task_id"], payload, actor_id=f"agent-{name}",
                                 idempotency_key=key, trace_id=trace)
        try:
            ActionGuard(name, lambda **kw: self._log(trace, kw["action"], kw["status"])).publish(topic)
            check_output(envelope, task=task, pool_ids=pool_ids, agent=name)
        except ActionNotPermitted as exc:
            self._log(trace, out.event_type, "OUTPUT_REJECTED", str(exc))
            return False
        except InvalidOutput as exc:
            self._log(trace, out.event_type, "INVALID_OUTPUT", ",".join(exc.codes), detail=exc.violations)
            return False
        self.publisher.publish(topic, envelope)
        self._log(trace, out.event_type, "PUBLISHED")
        return True

    def _log(self, trace_id: str, event_type: str, status: str, error: str | None = None, **extra: Any) -> None:
        self.steps.log(trace_id=trace_id, event_type=event_type, status=status, error=error, agent=self.agent.name, **extra)
