"""US-34 part 3 tests: the agent runner (REQ-AI-16/17, ADR-010). Fake lookup and publisher, no Docker needed."""
from __future__ import annotations

import json

import pytest
from app.harness.runner import AgentRunner, Context, Output, output_idempotency_key
from event_contracts import sample_envelope
from platform_kit import InMemoryIdempotencyStore, MessageProcessor
from platform_kit.steplog import StepLogger

POOL = {"property-1", "property-2"}
TASK = {"task_id": "task-abc", "trace_id": "trace-abcd1234", "pool_id": "pool-1", "state": "IN_DEBATE", "options": {}}


class Lookup:
    def __init__(self, task=TASK):
        self.task = task

    def task_by_trace(self, trace_id):
        return self.task if self.task and trace_id == self.task["trace_id"] else None

    def pool_ids(self, pool_id):
        return POOL


class Publisher:
    def __init__(self):
        self.sent = []

    def publish(self, topic, envelope):
        self.sent.append((topic, envelope))


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


def opinion(**over):
    p = {"agent": "matcher", "pool_id": "pool-1", "top1": "property-2", "confidence": 0.8, "reasons": ["cheap"],
         "ranking": [
             {"property_id": "property-2", "score": 0.9,
              "factors": {"price_fit": 0.315, "amenity_fit": 0.36, "rating_fit": 0.225}},
             {"property_id": "property-1", "score": 0.4,
              "factors": {"price_fit": 0.14, "amenity_fit": 0.16, "rating_fit": 0.1}},
         ]}
    return Output("debate.round.0.opinion", {**p, **over, "round": 0, "agent_version": "matcher-v1", "reflection": {}})


class Matcher:
    name, input_events = "matcher", frozenset({"ai.requests.parsed"})

    def __init__(self, outputs=None, boom=None, spend=0.0, clock=None):
        self.outputs, self.boom, self.spend, self.clock, self.seen = outputs, boom, spend, clock, []

    def handle(self, envelope, ctx: Context):
        self.seen.append(envelope["idempotency_key"])
        if self.boom:
            self.boom(ctx.guard)
        if self.clock:
            self.clock.now += self.spend
        return [opinion()] if self.outputs is None else self.outputs


def parsed(trace="trace-abcd1234", key="parsed-1"):
    env = sample_envelope("ai.requests.parsed", trace_id=trace, idempotency_key=key)
    env["payload"]["pool_id"] = "pool-1"
    return env


def rig(agent=None, task=TASK, fault=False, deadline=15.0, clock=None):
    clock, pub, steps = clock or Clock(), Publisher(), []
    runner = AgentRunner(agent or Matcher(), Lookup(task), pub, StepLogger("agent-matcher", steps.append),
                         deadline_s=deadline, fault_injection=fault, clock=clock, sleep=clock.sleep)
    return runner, pub, steps


def statuses(steps):
    return [s["status"] for s in steps]


def test_a_good_output_is_published_as_the_agents_own_message_on_the_right_topic():
    runner, pub, steps = rig()
    runner.handle(parsed())
    [(topic, env)] = pub.sent
    assert topic == "debate.round.0" and env["event_type"] == "debate.round.0.opinion"
    assert (env["trace_id"], env["actor_id"]) == (TASK["trace_id"], "agent-matcher")
    assert env["payload"]["task_id"] == TASK["task_id"]
    assert env["idempotency_key"] == "debate.round.0.opinion-task-abc-matcher" and statuses(steps) == ["PUBLISHED"]
    assert {"trace_id", "event_type", "service", "timestamp", "latency_ms", "status", "error"} <= set(steps[0])


def test_debate_outputs_use_their_contract_idempotency_keys():
    assert output_idempotency_key(
        "task-abc", "chair", Output("debate.round.1.challenge", {"challenge_id": "challenge-1"})
    ) == "debate.round.1.challenge-task-abc-challenge-1"
    assert output_idempotency_key(
        "task-abc", "risk", Output("debate.round.2.response", {"challenge_id": "challenge-1"})
    ) == "debate.round.2.response-task-abc-challenge-1"
    assert output_idempotency_key(
        "task-abc", "risk", Output("debate.round.2.vote", {"challenge_id": "challenge-1"})
    ) == "debate.round.2.vote-task-abc-risk"


def test_scheduled_outputs_acknowledge_only_after_the_runner_publishes_them():
    class ScheduledMatcher(Matcher):
        def __init__(self):
            super().__init__()
            self.published = []

        def outputs_published(self, task, outputs):
            self.published.append((task["task_id"], outputs))

    agent = ScheduledMatcher()
    runner, pub, _ = rig(agent=agent)

    runner.publish_for_task(TASK, [opinion()])

    assert len(pub.sent) == 1
    assert agent.published == [("task-abc", [opinion()])]


def test_scheduled_outputs_are_not_published_for_closed_tasks():
    runner, pub, _ = rig(task={**TASK, "state": "TIMED_OUT"})

    runner.publish_for_task(TASK, [opinion()])

    assert pub.sent == []


def test_the_pool_comes_from_the_message_when_the_task_row_has_not_learned_it_yet():
    runner, pub, steps = rig(task={k: v for k, v in TASK.items() if k != "pool_id"})
    runner.handle(parsed())
    assert len(pub.sent) == 1 and statuses(steps) == ["PUBLISHED"]


def test_event_types_the_agent_does_not_consume_are_ignored_quietly():
    runner, pub, steps = rig()
    runner.handle(sample_envelope("ai.requests.created", trace_id=TASK["trace_id"]))
    assert pub.sent == [] and steps == []


@pytest.mark.parametrize("task, why", [
    (None, "unknown trace"), ({**TASK, "state": "COMPLETED"}, "COMPLETED"), ({**TASK, "state": "FAILED"}, "FAILED"),
    ({**TASK, "state": "TIMED_OUT"}, "TIMED_OUT"),
])
def test_messages_for_an_unknown_or_closed_task_are_dropped_and_the_agent_never_runs(task, why):
    agent = Matcher()
    runner, pub, steps = rig(agent, task)
    runner.handle(parsed() if task else parsed(trace="trace-nobody1234"))
    assert agent.seen == [] and pub.sent == [] and statuses(steps) == ["DROPPED"] and why in steps[0]["error"]


def test_an_invalid_output_is_rejected_logged_with_every_reason_and_never_sent():
    bad = opinion(top1="property-9", reasons=[], ranking=[{"property_id": "property-9", "score": 3}])
    runner, pub, steps = rig(Matcher([bad]))
    runner.handle(parsed())
    assert pub.sent == [] and statuses(steps) == ["INVALID_OUTPUT"]
    assert {"UNKNOWN_PROPERTY", "SCORE_RANGE", "REASONS_EMPTY"} <= set(steps[0]["error"].split(","))


def test_one_bad_output_does_not_stop_the_good_one_next_to_it():
    runner, pub, steps = rig(Matcher([opinion(confidence=5), opinion()]))
    runner.handle(parsed())
    assert len(pub.sent) == 1 and statuses(steps) == ["INVALID_OUTPUT", "PUBLISHED"]


def test_an_agent_that_tries_a_forbidden_action_is_refused_and_nothing_is_published():
    runner, pub, steps = rig(Matcher(boom=lambda guard: guard.check("confirm_booking")))
    runner.handle(parsed())
    assert pub.sent == [] and statuses(steps) == ["ACTION_REFUSED", "OUTPUT_REJECTED"]
    assert "confirm_booking" in steps[1]["error"]


def test_an_output_on_a_topic_the_agent_may_not_publish_to_is_rejected():
    body = sample_envelope("ai.results.final")["payload"] | {"outcome": "NO_MATCH"}
    final = Output("ai.results.final", {k: v for k, v in body.items() if k != "task_id"})
    runner, pub, steps = rig(Matcher([final]))
    runner.handle(parsed())
    assert pub.sent == [] and statuses(steps) == ["ACTION_REFUSED", "OUTPUT_REJECTED"]


def test_an_output_that_arrives_after_the_deadline_is_dropped_not_sent():
    clock = Clock()
    runner, pub, steps = rig(Matcher(spend=20, clock=clock), deadline=15, clock=clock)
    runner.handle(parsed())
    assert pub.sent == [] and statuses(steps) == ["LATE_DROPPED"]


def test_a_slow_but_in_time_output_is_still_sent():
    clock = Clock()
    runner, pub, _ = rig(Matcher(spend=14, clock=clock), deadline=15, clock=clock)
    runner.handle(parsed())
    assert len(pub.sent) == 1


@pytest.mark.parametrize("fault, enabled, agent_name, sent", [
    ("invalid:matcher", True, "matcher", 0), ("invalid:matcher", False, "matcher", 1), ("invalid:risk", True, "matcher", 1),
])
def test_invalid_fault_injection_breaks_only_the_named_agent_and_only_when_enabled(fault, enabled, agent_name, sent):
    runner, pub, steps = rig(task={**TASK, "options": {"inject_fault": fault}}, fault=enabled)
    runner.handle(parsed())
    assert len(pub.sent) == sent
    assert statuses(steps) == (["PUBLISHED"] if sent else ["INVALID_OUTPUT"])
    assert sent or "TASK_MISMATCH" in steps[0]["error"]


def test_delay_fault_injection_makes_the_output_late_with_a_short_deadline_and_fine_with_a_long_one():
    task = {**TASK, "options": {"inject_fault": "delay:matcher:30"}}
    short, pub_short, steps = rig(task=task, fault=True, deadline=15)
    short.handle(parsed())
    assert pub_short.sent == [] and statuses(steps) == ["LATE_DROPPED"]
    long, pub_long, _ = rig(task=task, fault=True, deadline=60)
    long.handle(parsed())
    assert len(pub_long.sent) == 1


def test_through_the_message_processor_a_redelivered_message_gives_one_output_and_one_agent_run():
    agent = Matcher()
    runner, pub, _ = rig(agent)
    processor = MessageProcessor(group_id="agent-matcher", service_name="agent-matcher", handler=runner.handle,
                                 dedupe=InMemoryIdempotencyStore(), dlq_publisher=lambda t, e: None)

    class Msg:
        topic, partition, offset = (lambda s: "ai.requests"), (lambda s: 0), (lambda s: 0)
        value = lambda s: json.dumps(parsed()).encode()  # noqa: E731

    processor.process(Msg())
    processor.process(Msg())
    assert len(agent.seen) == 1 and len(pub.sent) == 1


def test_an_agent_that_crashes_is_retried_then_dead_lettered_and_nothing_is_published():
    def crash(guard):
        raise RuntimeError("model crashed")

    runner, pub, _ = rig(Matcher(boom=crash))
    dead = []
    processor = MessageProcessor(group_id="agent-matcher", service_name="agent-matcher", handler=runner.handle,
                                 dedupe=InMemoryIdempotencyStore(), dlq_publisher=lambda t, e: dead.append(t),
                                 backoff=(0, 0), sleep=lambda s: None)

    class Msg:
        topic, partition, offset = (lambda s: "ai.requests"), (lambda s: 0), (lambda s: 0)
        value = lambda s: json.dumps(parsed()).encode()  # noqa: E731

    assert processor.process(Msg()) == "DLQ" and dead == ["ai.requests.dlq"] and pub.sent == []
