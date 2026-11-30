from __future__ import annotations

from copy import deepcopy
from datetime import UTC, datetime, timedelta

from app.agents.chair import ROUND_TWO_SECONDS, ChairAgent
from app.agents.chair_store import validate_vote_for_challenge
from app.harness import plan as plan_logic
from app.harness.guard import ActionGuard
from app.harness.plan_store import PlanConflict
from app.harness.runner import AgentRunner, Context, Output, output_idempotency_key
from event_contracts import make_envelope
from platform_kit import TransientError
from platform_kit.steplog import StepLogger

TRACE = "trace-chair-0001"
TASK_ID = "task-chair-1"
PROPERTY_IDS = {"property-1", "property-2", "property-3"}


class Clock:
    def __init__(self):
        self.now = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)

    def __call__(self):
        return self.now


class MemoryChairStore:
    def __init__(self, task):
        self.tasks = {task["task_id"]: deepcopy(task)}

    def initialize(self, task_id, trace_id, pool_id, now, round0_deadline):
        task = self.tasks[task_id]
        if "chair" not in task:
            task["chair"] = {
                "phase": "COLLECTING_OPINIONS",
                "opinions": {},
                "responses": {},
                "votes": {},
                "challenges": [],
                "pool_id": pool_id,
                "started_at": now,
            }
            task["deadlines"] = {"round0": round0_deadline}
        return deepcopy(task)

    def get(self, task_id):
        task = self.tasks.get(task_id)
        return deepcopy(task) if task else None

    def record_opinion(self, task_id, agent, payload, message_id, event_at, now):
        task = self.tasks[task_id]
        if (
            task["chair"]["phase"] == "COLLECTING_OPINIONS"
            and event_at <= task["deadlines"]["round0"]
            and agent not in task["chair"]["opinions"]
        ):
            task["chair"]["opinions"][agent] = {"payload": deepcopy(payload), "message_id": message_id}
        return deepcopy(task)

    def record_round2(self, task_id, event_type, payload, event_at, now):
        chair = self.tasks[task_id]["chair"]
        if (
            chair["phase"] != "COLLECTING_VOTES"
            or event_at > self.tasks[task_id]["deadlines"]["round2"]
        ):
            return deepcopy(self.tasks[task_id])
        if event_type == "debate.round.2.response":
            chair["responses"].setdefault(payload["challenge_id"], deepcopy(payload))
        else:
            challenge = next(item for item in chair["challenges"] if item["to_agent"] == payload["agent"])
            validate_vote_for_challenge(payload, challenge)
            chair["votes"].setdefault(payload["agent"], deepcopy(payload))
        return deepcopy(self.tasks[task_id])

    def set_pending(self, task_id, phase, next_phase, outputs, now, fields=None):
        task = self.tasks[task_id]
        chair = task["chair"]
        if chair["phase"] != phase or "pending" in chair:
            return False
        chair["phase"] = next_phase
        chair["pending"] = {"created_at": now, "outputs": deepcopy(outputs)}
        for path, value in (fields or {}).items():
            target = task
            parts = path.split(".")
            for part in parts[:-1]:
                target = target.setdefault(part, {})
            target[parts[-1]] = deepcopy(value)
        return True

    def pending(self):
        return [
            deepcopy(task) for task in self.tasks.values()
            if task.get("chair", {}).get("pending", {}).get("outputs")
        ]

    def due(self, now):
        result = []
        for task in self.tasks.values():
            chair, deadlines = task.get("chair", {}), task.get("deadlines", {})
            phase = chair.get("phase")
            key = "round0" if phase == "COLLECTING_OPINIONS" else "round2" if phase == "COLLECTING_VOTES" else None
            if key and deadlines.get(key) and deadlines[key] <= now:
                result.append(deepcopy(task))
        return result

    def acknowledge(self, task_id, output_keys):
        task = self.tasks[task_id]
        pending = task["chair"].get("pending")
        if not pending:
            return
        pending["outputs"] = [
            row for row in pending["outputs"] if row["idempotency_key"] not in output_keys
        ]
        if not pending["outputs"]:
            task["chair"].pop("pending")

    def discard_pending(self, task_id):
        task = self.tasks[task_id]
        if task["state"] in {"COMPLETED", "FAILED", "TIMED_OUT"}:
            task["chair"].pop("pending", None)

    def mark_failed(self, task_id, reason, now, missing_agents):
        task = self.tasks[task_id]
        if task["chair"]["phase"] != "COLLECTING_OPINIONS":
            return False
        task["chair"]["phase"] = "FAILED"
        task["chair"]["failure"] = reason
        task["state"] = "FAILED"
        task["missing_agents"] = missing_agents
        return True


class MemoryPlanStore:
    def __init__(self, tasks):
        self.tasks = tasks
        self.plans = {}

    def get_by_trace(self, trace_id):
        plan = self.plans.get(trace_id)
        return deepcopy(plan) if plan else None

    def save(self, plan):
        current = self.plans.get(plan["trace_id"])
        if current is None and plan["version"] != 0:
            raise PlanConflict(plan["plan_id"])
        if current is not None and current["version"] != plan["version"]:
            raise PlanConflict(plan["plan_id"])
        stored = deepcopy(plan)
        stored["version"] += 1
        plan["version"] = stored["version"]
        self.plans[plan["trace_id"]] = stored
        task = self.tasks[plan["task_id"]]
        task["plan_id"] = stored["plan_id"]
        task["plan"] = plan_logic.summary(stored)


class MemoryPools:
    def __init__(self, pool):
        self.pool = pool

    def get(self, pool_id):
        return deepcopy(self.pool) if pool_id == self.pool["pool_id"] else None


class MemoryAvailability:
    def __init__(self, unavailable=None):
        self.unavailable = set(unavailable or [])
        self.calls = []

    def is_available(self, property_id, check_in, check_out):
        self.calls.append((property_id, check_in, check_out))
        return property_id not in self.unavailable


class MemoryEvidence:
    def __init__(self):
        self.messages = {}

    def add(self, task_id, trace_id, message_id, event_type, payload):
        self.messages[message_id] = {
            "task_id": task_id,
            "trace_id": trace_id,
            "idempotency_key": message_id,
            "event_type": event_type,
            "payload": deepcopy(payload),
        }

    def get_messages(self, task_id, trace_id, message_ids):
        missing = [
            message_id for message_id in message_ids
            if message_id not in self.messages
            or self.messages[message_id]["task_id"] != task_id
            or self.messages[message_id]["trace_id"] != trace_id
        ]
        if missing:
            raise TransientError("debate evidence has not been persisted yet")
        return [deepcopy(self.messages[message_id]) for message_id in message_ids]


class MemoryLookup:
    def __init__(self, store):
        self.store = store

    def task_by_trace(self, trace_id):
        return next(
            (deepcopy(task) for task in self.store.tasks.values() if task["trace_id"] == trace_id),
            None,
        )

    def pool_ids(self, pool_id):
        return set(PROPERTY_IDS) if pool_id == f"pool-{TASK_ID}" else set()


class EvidencePublisher:
    def __init__(self, evidence):
        self.evidence = evidence
        self.sent = []

    def publish(self, topic, envelope):
        self.sent.append((topic, envelope))
        self.evidence.add(
            envelope["payload"]["task_id"],
            envelope["trace_id"],
            envelope["idempotency_key"],
            envelope["event_type"],
            envelope["payload"],
        )


def pool(properties=None, requirements=None, created_at=None):
    properties = properties if properties is not None else [
        {"property_id": "property-1", "nightly_price": 100},
        {"property_id": "property-2", "nightly_price": 130},
        {"property_id": "property-3", "nightly_price": 90},
    ]
    properties = [
        {
            "city": "San Jose",
            "property_type": "APARTMENT",
            "capacity": 2,
            "rating": 4.5,
            "review_count": 10,
            "amenities": [],
            **item,
        }
        for item in properties
    ]
    return {
        "pool_id": f"pool-{TASK_ID}",
        "task_id": TASK_ID,
        "trace_id": TRACE,
        "created_at": (created_at or datetime(2026, 12, 1, 12, 0, tzinfo=UTC)).isoformat(),
        "requirements": requirements or {
            "city": "San Jose",
            "guests": 2,
            "check_in": "2026-12-10",
            "check_out": "2026-12-12",
        },
        "properties": properties,
    }


def rig(properties=None, requirements=None, unavailable=None):
    clock = Clock()
    pool_doc = pool(properties, requirements, clock.now)
    task = {
        "task_id": TASK_ID,
        "trace_id": TRACE,
        "state": "PLANNING",
        "pool_id": None,
        "options": {},
    }
    store = MemoryChairStore(task)
    plans = MemoryPlanStore(store.tasks)
    evidence = MemoryEvidence()
    availability = MemoryAvailability(unavailable)
    agent = ChairAgent(store, plans, MemoryPools(pool_doc), availability, evidence, clock=clock)
    ctx = Context(deepcopy(task), PROPERTY_IDS, ActionGuard("chair"))
    return agent, store, plans, evidence, availability, clock, ctx, pool_doc


def envelope(event_type, payload, key, at):
    result = make_envelope(
        event_type,
        "ai_task",
        TASK_ID,
        {"task_id": TASK_ID, **payload},
        actor_id=f"agent-{payload['agent']}" if "agent" in payload else "agent-parser",
        idempotency_key=key,
        trace_id=TRACE,
    )
    result["timestamp"] = plan_logic.iso(at)
    return result


def parsed_event(pool_doc, now):
    return envelope(
        "ai.requests.parsed",
        {
            "requirements": pool_doc["requirements"],
            "pool_id": pool_doc["pool_id"],
            "pool_size": len(pool_doc["properties"]),
        },
        f"ai.requests.parsed-{TASK_ID}",
        now,
    )


def opinion_event(agent_name, now):
    rankings = {
        "matcher": [
            {"property_id": "property-1", "score": 0.9},
            {"property_id": "property-2", "score": 0.8},
            {"property_id": "property-3", "score": 0.7},
        ],
        "risk": [
            {"property_id": "property-2", "score": 0.9},
            {"property_id": "property-1", "score": 0.6},
            {"property_id": "property-3", "score": 0.5},
        ],
        "value": [
            {"property_id": "property-2", "score": 0.9},
            {"property_id": "property-1", "score": 0.8},
            {"property_id": "property-3", "score": 0.7},
        ],
    }
    ranking = [
        {**row, "factors": {"score": row["score"]}}
        for row in rankings[agent_name]
    ]
    key = f"debate.round.0.opinion-{TASK_ID}-{agent_name}"
    payload = {
        "agent": agent_name,
        "round": 0,
        "agent_version": f"{agent_name}-v1",
        "pool_id": f"pool-{TASK_ID}",
        "ranking": ranking,
        "top1": ranking[0]["property_id"],
        "reasons": [f"{agent_name} ranked the stored candidate evidence."],
        "confidence": 0.8,
        "reflection": {"cycles": 0, "checks": [], "action": "KEEP"},
    }
    return key, envelope("debate.round.0.opinion", payload, key, now)


def publish(agent, store, evidence, outputs):
    task = store.get(TASK_ID)
    runner = AgentRunner(
        agent,
        MemoryLookup(store),
        EvidencePublisher(evidence),
        StepLogger("test-chair", lambda entry: None),
        deadline_s=15,
    )
    runner.publish_for_task(task, outputs)


def test_full_debate_persists_plan_collects_votes_and_rechecks_availability():
    agent, store, plans, evidence, availability, clock, ctx, pool_doc = rig()
    assert agent.handle(parsed_event(pool_doc, clock.now), ctx) == []

    for agent_name in ("matcher", "risk", "value"):
        key, event = opinion_event(agent_name, clock.now)
        evidence.add(TASK_ID, TRACE, key, event["event_type"], event["payload"])
        challenges = agent.handle(event, ctx)

    assert len(challenges) == 4
    state = store.get(TASK_ID)["chair"]
    assert state["phase"] == "COLLECTING_VOTES"
    assert 0 <= state["disagreement"] <= 1
    assert {item["to_agent"] for item in state["challenges"]} == {"matcher", "risk", "value", "auditor"}
    publish(agent, store, evidence, challenges)

    final = []
    for challenge in state["challenges"]:
        agent_name = challenge["to_agent"]
        refs = challenge["evidence_refs"]
        response = Output("debate.round.2.response", {
            "round": 2,
            "challenge_id": challenge["challenge_id"],
            "agent": agent_name,
            "answer": "Stored evidence supports the selected candidate.",
            "evidence_refs": refs,
            "factors_considered": {},
        })
        vote = Output("debate.round.2.vote", {
            "round": 2,
            "agent": agent_name,
            "vote": "KEEP",
            "chosen_property_id": challenge["subject_property_id"],
            "reason": "The stored evidence supports keeping the leader.",
            "evidence_refs": refs,
        })
        for output in (response, vote):
            key = output_idempotency_key(TASK_ID, agent_name, output)
            payload = {"task_id": TASK_ID, **output.payload}
            evidence.add(TASK_ID, TRACE, key, output.event_type, payload)
            results = agent.handle(envelope(output.event_type, output.payload, key, clock.now), ctx)
            if results:
                final = results

    assert len(final) == 1
    assert final[0].event_type == "ai.results.final"
    assert final[0].payload["outcome"] == "CONSENSUS"
    assert final[0].payload["recommended_property_id"] == "property-2"
    assert final[0].payload["decision_rule_applied"]
    assert len(availability.calls) >= 1
    assert plans.get_by_trace(TRACE)["status"] == "COMPLETED"
    publish(agent, store, evidence, final)
    assert store.get(TASK_ID)["chair"]["phase"] == "DECIDED"


def test_round_zero_deadline_allows_two_opinions_and_marks_partial_plan():
    agent, store, plans, evidence, _, clock, ctx, pool_doc = rig()
    agent.handle(parsed_event(pool_doc, clock.now), ctx)
    for agent_name in ("matcher", "risk"):
        key, event = opinion_event(agent_name, clock.now)
        evidence.add(TASK_ID, TRACE, key, event["event_type"], event["payload"])
        assert agent.handle(event, ctx) == []

    deadline = clock.now + timedelta(seconds=15)
    batches = agent.sweep(deadline)

    assert len(batches) == 1 and len(batches[0][1]) == 3
    step = plan_logic.step(plans.get_by_trace(TRACE), 3)
    assert step["status"] == "DONE"
    assert plans.get_by_trace(TRACE)["changes"][0]["change"] == "COMPLETED_PARTIAL"
    assert store.get(TASK_ID)["deadlines"]["round2"] == deadline + timedelta(seconds=ROUND_TWO_SECONDS)


def test_round_zero_deadline_without_quorum_fails_instead_of_guessing():
    agent, store, plans, evidence, _, clock, ctx, pool_doc = rig()
    agent.handle(parsed_event(pool_doc, clock.now), ctx)
    key, event = opinion_event("matcher", clock.now)
    evidence.add(TASK_ID, TRACE, key, event["event_type"], event["payload"])
    agent.handle(event, ctx)

    assert agent.sweep(clock.now + timedelta(seconds=15)) == []
    task = store.get(TASK_ID)
    assert task["state"] == "FAILED"
    assert task["chair"]["phase"] == "FAILED"
    assert plans.get_by_trace(TRACE)["status"] == "STOPPED"


def test_round_zero_opinion_arriving_after_its_event_deadline_is_ignored():
    agent, store, _, evidence, _, clock, ctx, pool_doc = rig()
    agent.handle(parsed_event(pool_doc, clock.now), ctx)
    key, event = opinion_event("matcher", clock.now + timedelta(seconds=16))
    evidence.add(TASK_ID, TRACE, key, event["event_type"], event["payload"])

    assert agent.handle(event, ctx) == []
    assert store.get(TASK_ID)["chair"]["opinions"] == {}


def test_sweep_discards_pending_outputs_after_a_task_is_closed():
    agent, store, _, _, _, clock, ctx, pool_doc = rig()
    agent.handle(parsed_event(pool_doc, clock.now), ctx)
    store.set_pending(
        TASK_ID,
        "COLLECTING_OPINIONS",
        "COLLECTING_VOTES",
        [{"idempotency_key": "challenge-1", "event_type": "debate.round.1.challenge", "payload": {}}],
        clock.now,
        {"deadlines.round2": clock.now},
    )
    store.tasks[TASK_ID]["state"] = "TIMED_OUT"

    assert agent.sweep(clock.now) == []
    assert store.pending() == []


def test_round_two_deadline_returns_a_partial_decision_with_missing_agents():
    agent, store, _, evidence, _, clock, ctx, pool_doc = rig()
    agent.handle(parsed_event(pool_doc, clock.now), ctx)
    for agent_name in ("matcher", "risk"):
        key, event = opinion_event(agent_name, clock.now)
        evidence.add(TASK_ID, TRACE, key, event["event_type"], event["payload"])
        agent.handle(event, ctx)

    round_zero_deadline = clock.now + timedelta(seconds=15)
    clock.now = round_zero_deadline
    _, challenges = agent.sweep(clock.now)[0]
    publish(agent, store, evidence, challenges)

    clock.now = round_zero_deadline + timedelta(seconds=ROUND_TWO_SECONDS)
    _, final_outputs = agent.sweep(clock.now)[0]

    assert len(final_outputs) == 1
    assert final_outputs[0].event_type == "ai.results.final"
    assert final_outputs[0].payload["outcome"] == "PARTIAL"
    assert {"value", "matcher", "risk", "auditor"} <= set(final_outputs[0].payload["missing_agents"])
    publish(agent, store, evidence, final_outputs)


def test_empty_pool_returns_no_match_without_waiting_for_agents():
    agent, store, plans, _, availability, clock, ctx, pool_doc = rig(properties=[])

    outputs = agent.handle(parsed_event(pool_doc, clock.now), ctx)

    assert len(outputs) == 1
    assert outputs[0].event_type == "ai.results.final"
    assert outputs[0].payload["outcome"] == "NO_MATCH"
    assert outputs[0].payload["recommended_property_id"] is None
    assert availability.calls == []
    assert plans.get_by_trace(TRACE)["status"] == "COMPLETED"
    publish(agent, store, _, outputs)


def test_auditor_switch_to_an_ignored_property_is_counted_not_dropped():
    agent, store, plans, evidence, availability, clock, ctx, pool_doc = rig()
    agent.handle(parsed_event(pool_doc, clock.now), ctx)
    for agent_name in ("matcher", "risk", "value"):
        key, event = opinion_event(agent_name, clock.now)
        evidence.add(TASK_ID, TRACE, key, event["event_type"], event["payload"])
        challenges = agent.handle(event, ctx)
    publish(agent, store, evidence, challenges)
    state = store.get(TASK_ID)["chair"]
    audit = next(item for item in state["challenges"] if item["to_agent"] == "auditor")
    ignored = next(
        property_id for property_id in sorted(PROPERTY_IDS)
        if property_id not in {audit["subject_property_id"], audit.get("rival_property_id")}
    )
    final = []
    for challenge in state["challenges"]:
        agent_name = challenge["to_agent"]
        switch = agent_name == "auditor"
        response = Output("debate.round.2.response", {
            "round": 2,
            "challenge_id": challenge["challenge_id"],
            "agent": agent_name,
            "answer": "Stored evidence was reviewed.",
            "evidence_refs": challenge["evidence_refs"],
            "factors_considered": {},
        })
        vote = Output("debate.round.2.vote", {
            "round": 2,
            "agent": agent_name,
            "vote": "SWITCH" if switch else "KEEP",
            "chosen_property_id": ignored if switch else challenge["subject_property_id"],
            "reason": "A fairness objection names an ignored property." if switch else "Keep the leader.",
            "evidence_refs": challenge["evidence_refs"],
        })
        for output in (response, vote):
            key = output_idempotency_key(TASK_ID, agent_name, output)
            evidence.add(TASK_ID, TRACE, key, output.event_type, {"task_id": TASK_ID, **output.payload})
            results = agent.handle(envelope(output.event_type, output.payload, key, clock.now), ctx)
            if results:
                final = results
    payload = final[0].payload
    assert payload["missing_agents"] == []
    assert payload["vote_tally"]["SWITCH"] == 1
    assert payload["vote_tally"]["by_property"][ignored] == 1
    assert any(row["agent"] == "auditor" and row["chosen_property_id"] == ignored for row in payload["dissent"])
