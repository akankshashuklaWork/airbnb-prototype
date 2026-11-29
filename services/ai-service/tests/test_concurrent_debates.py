from __future__ import annotations

import queue
import threading
import time
from copy import deepcopy
from datetime import UTC, datetime

import pytest
from app.agents.auditor import AuditorAgent
from app.agents.chair import ChairAgent
from app.agents.matcher import MatcherAgent
from app.agents.risk import RiskAgent
from app.agents.value import ValueAgent
from app.domain.debate_audit import audit_debate, check_task, replay_decision
from app.harness.runner import AgentRunner
from event_contracts import make_envelope
from platform_kit import TransientError
from platform_kit.steplog import StepLogger
from test_chair import MemoryAvailability, MemoryChairStore, MemoryPlanStore

CHECK_IN, CHECK_OUT = "2027-03-10", "2027-03-13"


class LockedStore:
    def __init__(self, store, lock):
        self._store, self._lock = store, lock

    def __getattr__(self, name):
        attribute = getattr(self._store, name)
        if not callable(attribute):
            return attribute

        def locked(*args, **kwargs):
            with self._lock:
                return attribute(*args, **kwargs)

        return locked


class World:
    def __init__(self, tasks, pools, features, unavailable=()):
        self.lock = threading.RLock()
        first, *rest = tasks
        self.chair_store = MemoryChairStore(first)
        for task in rest:
            self.chair_store.tasks[task["task_id"]] = deepcopy(task)
        self.plans = MemoryPlanStore(self.chair_store.tasks)
        self.pools = {pool["pool_id"]: pool for pool in pools}
        self.features = features
        self.rows = []
        self.keys = set()
        self.availability = MemoryAvailability(unavailable)

    def get(self, pool_id):
        with self.lock:
            pool = self.pools.get(pool_id)
            return deepcopy(pool) if pool else None

    def get_pool(self, pool_id):
        return self.get(pool_id)

    def get_features(self, property_ids):
        return [deepcopy(self.features[item]) for item in property_ids if item in self.features]

    def task_by_trace(self, trace_id):
        with self.lock:
            return next(
                (deepcopy(task) for task in self.chair_store.tasks.values() if task["trace_id"] == trace_id),
                None,
            )

    def pool_ids(self, pool_id):
        pool = self.get(pool_id)
        return {item["property_id"] for item in pool["properties"]} if pool else set()

    def get_messages(self, task_id, trace_id, message_ids):
        with self.lock:
            by_key = {row["idempotency_key"]: row for row in self.rows}
            found = []
            for message_id in message_ids:
                row = by_key.get(message_id)
                if row is None or row["task_id"] != task_id or row["trace_id"] != trace_id:
                    raise TransientError("debate evidence has not been persisted yet")
                found.append(deepcopy(row))
            return found

    def record(self, envelope):
        with self.lock:
            if envelope["idempotency_key"] in self.keys:
                return
            self.keys.add(envelope["idempotency_key"])
            self.rows.append({
                "idempotency_key": envelope["idempotency_key"],
                "trace_id": envelope["trace_id"],
                "task_id": envelope["payload"]["task_id"],
                "event_type": envelope["event_type"],
                "producer": envelope["actor_id"],
                "payload": deepcopy(envelope["payload"]),
                "seq": len(self.rows) + 1,
            })
            if envelope["event_type"] == "ai.results.final":
                task = self.chair_store.tasks[envelope["payload"]["task_id"]]
                task["state"] = "AWAITING_APPROVAL"

    def rows_for(self, task_id=None, trace_id=None):
        with self.lock:
            return [
                deepcopy(row) for row in self.rows
                if row["task_id"] == task_id or row["trace_id"] == trace_id
            ]


class Bus:
    def __init__(self, world):
        self.world = world
        self.queues = []
        self.errors = []

    def subscribe(self):
        inbox = queue.Queue()
        self.queues.append(inbox)
        return inbox

    def publish(self, topic, envelope):
        self.world.record(envelope)
        for inbox in self.queues:
            inbox.put((envelope, 0))


def consume(bus, inbox, handler, stop):
    while not stop.is_set():
        try:
            envelope, attempt = inbox.get(timeout=0.05)
        except queue.Empty:
            continue
        try:
            handler(envelope)
        except TransientError:
            if attempt < 200:
                time.sleep(0.005)
                inbox.put((envelope, attempt + 1))
            else:
                bus.errors.append(("transient", envelope["idempotency_key"]))
        except Exception as exc:
            bus.errors.append((type(exc).__name__, str(exc), envelope["idempotency_key"]))


def candidate(property_id, city, price, rating, reviews, amenities):
    return {
        "property_id": property_id,
        "city": city,
        "property_type": "APARTMENT",
        "nightly_price": price,
        "capacity": 4,
        "rating": rating,
        "review_count": reviews,
        "amenities": amenities,
    }


def feature(property_id, cancel=0.02, stays=30, complaints=0.01, reviews=30, rate=97.0, minutes=60):
    return {
        "property_id": property_id,
        "host_id": f"host-{property_id}",
        "host_cancel_rate": cancel,
        "host_stay_count": stays,
        "cleanliness_complaint_rate": complaints,
        "cleanliness_review_count": reviews,
        "response_rate": rate,
        "response_time": minutes,
    }


def scenario(now):
    shared = [
        candidate("prop-sj-1", "San Jose", 120, 4.8, 40, ["wifi", "kitchen"]),
        candidate("prop-sj-2", "San Jose", 95, 4.4, 12, ["wifi"]),
        candidate("prop-sj-3", "San Jose", 160, 4.9, 210, ["wifi", "kitchen", "pool"]),
        candidate("prop-sj-4", "San Jose", 110, 4.1, 3, ["wifi", "parking"]),
    ]
    other = [
        candidate("prop-fr-1", "Fresno", 80, 4.6, 25, ["wifi", "parking"]),
        candidate("prop-fr-2", "Fresno", 70, 4.2, 9, ["kitchen"]),
        candidate("prop-fr-3", "Fresno", 130, 4.95, 150, ["wifi", "pool", "kitchen"]),
    ]
    specs = [
        ("a", "San Jose", shared, {"max_price_per_night": 150, "required_amenities": ["wifi"]}),
        ("b", "San Jose", shared, {"min_rating": 4.5, "required_amenities": ["kitchen"]}),
        ("c", "Fresno", other, {"max_price_per_night": 140}),
    ]
    tasks, pools = [], []
    for name, city, properties, extra in specs:
        task_id, trace_id = f"task-us31-{name}", f"trace-us31-{name}-0001"
        pool_id = f"pool-{task_id}"
        requirements = {
            "city": city,
            "check_in": CHECK_IN,
            "check_out": CHECK_OUT,
            "nights": 3,
            "guests": 2,
            "max_price_per_night": None,
            "min_rating": None,
            "required_amenities": [],
            "property_types": [],
            "soft_preferences": [],
            **extra,
        }
        tasks.append({
            "task_id": task_id,
            "trace_id": trace_id,
            "state": "PLANNING",
            "pool_id": pool_id,
            "options": {},
        })
        pools.append({
            "pool_id": pool_id,
            "task_id": task_id,
            "trace_id": trace_id,
            "created_at": now.isoformat(),
            "requirements": requirements,
            "properties": deepcopy(properties),
        })
    features = {
        item["property_id"]: feature(item["property_id"])
        for item in shared + other
    }
    features["prop-sj-3"] = feature("prop-sj-3", cancel=0.2, stays=40)
    features["prop-fr-3"] = feature("prop-fr-3", rate=60.0)
    return tasks, pools, features


def run_concurrent_debates(tasks, pools, features, unavailable=(), timeout=30.0):
    world = World(tasks, pools, features, unavailable)
    bus = Bus(world)
    steps = StepLogger("test-us31", lambda entry: None)
    chair = ChairAgent(
        LockedStore(world.chair_store, world.lock),
        LockedStore(world.plans, world.lock),
        world,
        world.availability,
        world,
    )
    agents = [
        MatcherAgent(world, world),
        ValueAgent(world, world),
        RiskAgent(world, world),
        AuditorAgent(world),
        chair,
    ]
    stop = threading.Event()
    threads = []
    for agent in agents:
        runner = AgentRunner(agent, world, bus, steps, deadline_s=15)
        inbox = bus.subscribe()
        threads.append(threading.Thread(target=consume, args=(bus, inbox, runner.handle, stop), daemon=True))
    for thread in threads:
        thread.start()
    for task, pool in zip(tasks, pools, strict=True):
        envelope = make_envelope(
            "ai.requests.parsed",
            "ai_task",
            task["task_id"],
            {
                "task_id": task["task_id"],
                "requirements": pool["requirements"],
                "pool_id": pool["pool_id"],
                "pool_size": len(pool["properties"]),
                "parser": {"method": "rules", "model": "deterministic-rules", "version": "1"},
            },
            actor_id="agent-parser",
            idempotency_key=f"ai.requests.parsed-{task['task_id']}",
            trace_id=task["trace_id"],
        )
        bus.publish("ai.requests", envelope)
    deadline = time.monotonic() + timeout
    expected = {task["task_id"] for task in tasks}
    while time.monotonic() < deadline:
        with world.lock:
            done = {row["task_id"] for row in world.rows if row["event_type"] == "ai.results.final"}
        if done >= expected:
            break
        time.sleep(0.02)
    time.sleep(0.2)
    stop.set()
    for thread in threads:
        thread.join(timeout=2)
    return world, bus


@pytest.fixture(scope="module")
def concurrent_run():
    now = datetime.now(UTC)
    tasks, pools, features = scenario(now)
    world, bus = run_concurrent_debates(tasks, pools, features, unavailable={"prop-sj-1"})
    return tasks, pools, world, bus


def test_three_concurrent_debates_each_finish_with_a_final_result(concurrent_run):
    tasks, pools, world, bus = concurrent_run
    assert bus.errors == []
    for task in tasks:
        finals = [
            row for row in world.rows
            if row["task_id"] == task["task_id"] and row["event_type"] == "ai.results.final"
        ]
        assert len(finals) == 1
        assert finals[0]["payload"]["recommended_property_id"] is not None


def test_every_message_belongs_to_exactly_one_debate_and_traces_do_not_mix(concurrent_run):
    tasks, pools, world, bus = concurrent_run
    traces = {task["trace_id"]: task["task_id"] for task in tasks}
    assert world.rows
    for row in world.rows:
        assert traces[row["trace_id"]] == row["task_id"] == row["payload"]["task_id"]
    per_task = [len(world.rows_for(task_id=task["task_id"], trace_id=task["trace_id"])) for task in tasks]
    assert sum(per_task) == len(world.rows)


def test_per_trace_audit_finds_no_foreign_messages_and_replay_matches(concurrent_run):
    tasks, pools, world, bus = concurrent_run
    for task, pool in zip(tasks, pools, strict=True):
        rows = world.rows_for(task_id=task["task_id"], trace_id=task["trace_id"])
        report = check_task(task, pool, rows)
        assert report["violations"] == []
        assert report["isolated"] is True
        assert report["replay"] == {"matches": True, "error": None, "differences": {}}
        final = next(row for row in rows if row["event_type"] == "ai.results.final")["payload"]
        own = {item["property_id"] for item in pool["properties"]}
        assert final["recommended_property_id"] in own
        assert set(final["decision_inputs"]["available_property_ids"]) <= own
        assert final["decision_inputs"]["pool_id"] == pool["pool_id"]


def test_votes_and_opinions_are_tied_to_their_own_trace(concurrent_run):
    tasks, pools, world, bus = concurrent_run
    for task in tasks:
        rows = world.rows_for(task_id=task["task_id"], trace_id=task["trace_id"])
        votes = [row for row in rows if row["event_type"] == "debate.round.2.vote"]
        opinions = [row for row in rows if row["event_type"] == "debate.round.0.opinion"]
        assert {row["payload"]["agent"] for row in votes} == {"matcher", "risk", "value", "auditor"}
        assert {row["payload"]["agent"] for row in opinions} == {"matcher", "risk", "value"}
        for row in votes + opinions:
            assert row["trace_id"] == task["trace_id"]
            assert row["idempotency_key"].startswith(f"{row['event_type']}-{task['task_id']}")


def test_unavailable_property_is_never_recommended_and_is_recorded(concurrent_run):
    tasks, pools, world, bus = concurrent_run
    for task in tasks[:2]:
        rows = world.rows_for(task_id=task["task_id"], trace_id=task["trace_id"])
        final = next(row for row in rows if row["event_type"] == "ai.results.final")["payload"]
        assert final["recommended_property_id"] != "prop-sj-1"
        assert "prop-sj-1" not in final["decision_inputs"]["available_property_ids"]
        assert final["decision_inputs"]["availability_checked"] is True


def test_foreign_message_from_another_debate_is_detected(concurrent_run):
    tasks, pools, world, bus = concurrent_run
    first, second = tasks[0], tasks[2]
    rows = world.rows_for(task_id=first["task_id"], trace_id=first["trace_id"])
    foreign = next(
        row for row in world.rows_for(task_id=second["task_id"], trace_id=second["trace_id"])
        if row["event_type"] == "debate.round.2.vote"
    )
    codes = {item["code"] for item in audit_debate(first, pools[0], [*rows, foreign])}
    assert {"TRACE_FOREIGN", "TASK_FOREIGN", "KEY_FOREIGN"} <= codes


def test_message_with_own_trace_but_another_pool_property_is_detected(concurrent_run):
    tasks, pools, world, bus = concurrent_run
    task = tasks[0]
    rows = world.rows_for(task_id=task["task_id"], trace_id=task["trace_id"])
    vote = deepcopy(next(row for row in rows if row["event_type"] == "debate.round.2.vote"))
    vote["idempotency_key"] = f"debate.round.2.vote-{task['task_id']}-forged"
    vote["payload"]["vote"] = "SWITCH"
    vote["payload"]["chosen_property_id"] = "prop-fr-1"
    codes = [item["code"] for item in audit_debate(task, pools[0], [*rows, vote])]
    assert "PROPERTY_FOREIGN" in codes
    assert "DUPLICATE_VOTE" in codes


def test_evidence_reference_to_another_debate_is_detected(concurrent_run):
    tasks, pools, world, bus = concurrent_run
    task, other = tasks[0], tasks[1]
    rows = world.rows_for(task_id=task["task_id"], trace_id=task["trace_id"])
    other_key = next(
        row["idempotency_key"] for row in world.rows_for(task_id=other["task_id"], trace_id=other["trace_id"])
        if row["event_type"] == "debate.round.0.opinion"
    )
    tampered = deepcopy(rows)
    vote = next(row for row in tampered if row["event_type"] == "debate.round.2.vote")
    vote["payload"]["evidence_refs"] = [*vote["payload"]["evidence_refs"], other_key]
    codes = [item["code"] for item in audit_debate(task, pools[0], tampered)]
    assert codes == ["EVIDENCE_FOREIGN"]


def test_pool_of_another_task_is_detected(concurrent_run):
    tasks, pools, world, bus = concurrent_run
    task = tasks[0]
    rows = world.rows_for(task_id=task["task_id"], trace_id=task["trace_id"])
    codes = {item["code"] for item in audit_debate(task, pools[2], rows)}
    assert {"POOL_FOREIGN", "POOL_MISMATCH", "PROPERTY_FOREIGN"} <= codes


def test_replay_detects_a_changed_stored_vote(concurrent_run):
    tasks, pools, world, bus = concurrent_run
    task, pool = tasks[2], pools[2]
    rows = world.rows_for(task_id=task["task_id"], trace_id=task["trace_id"])
    final = next(row for row in rows if row["event_type"] == "ai.results.final")["payload"]
    loser = next(
        item["property_id"] for item in pool["properties"]
        if item["property_id"] != final["recommended_property_id"]
    )
    tampered = deepcopy(rows)
    for row in tampered:
        if row["event_type"] == "debate.round.2.vote":
            row["payload"]["vote"] = "SWITCH"
            row["payload"]["chosen_property_id"] = loser
    report = check_task(task, pool, tampered)
    assert report["replay"]["matches"] is False
    assert "recommended_property_id" in report["replay"]["differences"]


def test_replay_detects_a_changed_availability_record(concurrent_run):
    tasks, pools, world, bus = concurrent_run
    task, pool = tasks[2], pools[2]
    rows = deepcopy(world.rows_for(task_id=task["task_id"], trace_id=task["trace_id"]))
    final = next(row for row in rows if row["event_type"] == "ai.results.final")["payload"]
    final["decision_inputs"]["available_property_ids"] = []
    replayed = replay_decision(pool, rows)
    assert replayed["recommended_property_id"] is None
    assert check_task(task, pool, rows)["replay"]["matches"] is False


def test_missing_decision_inputs_make_a_final_not_replayable(concurrent_run):
    tasks, pools, world, bus = concurrent_run
    task, pool = tasks[1], pools[1]
    rows = deepcopy(world.rows_for(task_id=task["task_id"], trace_id=task["trace_id"]))
    next(row for row in rows if row["event_type"] == "ai.results.final")["payload"].pop("decision_inputs")
    report = check_task(task, pool, rows)
    assert [item["code"] for item in report["violations"]] == ["NOT_REPLAYABLE"]
    assert report["replay"]["matches"] is False


def test_decision_input_pointing_at_a_missing_message_is_detected(concurrent_run):
    tasks, pools, world, bus = concurrent_run
    task, pool = tasks[1], pools[1]
    rows = world.rows_for(task_id=task["task_id"], trace_id=task["trace_id"])
    without_vote = [
        row for row in rows
        if not (row["event_type"] == "debate.round.2.vote" and row["payload"]["agent"] == "risk")
    ]
    report = check_task(task, pool, without_vote)
    assert "INPUT_MISSING" in {item["code"] for item in report["violations"]}
    assert report["replay"]["matches"] is False


def test_no_match_decision_records_its_inputs_and_replays():
    from test_chair import TASK_ID, TRACE, parsed_event, rig

    agent, store, plans, evidence, availability, clock, ctx, pool_doc = rig(properties=[])
    outputs = agent.handle(parsed_event(pool_doc, clock.now), ctx)
    final = outputs[0].payload
    assert final["decision_inputs"] == {
        "pool_id": pool_doc["pool_id"],
        "opinion_message_ids": {},
        "challenge_message_ids": [],
        "response_message_ids": [],
        "vote_message_ids": {},
        "available_property_ids": [],
        "availability_checked": False,
    }
    task = {"task_id": TASK_ID, "trace_id": TRACE, "pool_id": pool_doc["pool_id"]}
    rows = [
        {
            "idempotency_key": f"ai.requests.parsed-{TASK_ID}",
            "trace_id": TRACE,
            "task_id": TASK_ID,
            "event_type": "ai.requests.parsed",
            "producer": "agent-parser",
            "payload": {"task_id": TASK_ID, "pool_id": pool_doc["pool_id"]},
        },
        {
            "idempotency_key": f"ai.results.final-{TASK_ID}",
            "trace_id": TRACE,
            "task_id": TASK_ID,
            "event_type": "ai.results.final",
            "producer": "agent-chair",
            "payload": {"task_id": TASK_ID, **final},
        },
    ]
    report = check_task(task, pool_doc, rows)
    assert report["violations"] == []
    assert report["replay"] == {"matches": True, "error": None, "differences": {}}
