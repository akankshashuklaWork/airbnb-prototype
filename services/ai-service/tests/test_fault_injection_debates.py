from __future__ import annotations

import threading
import time
from copy import deepcopy
from datetime import UTC, datetime, timedelta

import pytest
from app.agents.auditor import AuditorAgent
from app.agents.chair import ROUND_TWO_SECONDS, ROUND_ZERO_SECONDS, ChairAgent
from app.agents.matcher import MatcherAgent
from app.agents.risk import RiskAgent
from app.agents.value import ValueAgent
from app.domain.debate_audit import check_task
from app.harness.runner import AgentRunner
from event_contracts import make_envelope
from platform_kit.steplog import StepLogger
from test_concurrent_debates import Bus, LockedStore, World, consume, scenario

AGENT_DEADLINES = {"matcher": 15.0, "value": 15.0, "risk": 15.0, "auditor": 10.0, "chair": 60.0}
TASK_TIMEOUT_SECONDS = 60


class ChairClock:
    def __init__(self, start):
        self.now = start
        self.lock = threading.Lock()

    def __call__(self):
        with self.lock:
            return self.now

    def advance(self, seconds):
        with self.lock:
            self.now = self.now + timedelta(seconds=seconds)


class RunnerTimer:
    def __init__(self):
        self.elapsed = 0.0
        self.slept = []

    def __call__(self):
        return self.elapsed

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.elapsed += seconds


def stored(world, task_id, event_type=None):
    with world.lock:
        return [
            deepcopy(row) for row in world.rows
            if row["task_id"] == task_id and (event_type is None or row["event_type"] == event_type)
        ]


def wait_for(condition, seconds=10.0):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.01)
    return False


def run_debate(fault=None, enabled=True):
    start = datetime.now(UTC)
    tasks, pools, features = scenario(start)
    task, pool = tasks[2], pools[2]
    if fault is not None:
        task["options"] = {"inject_fault": fault}
    world = World([task], [pool], features)
    bus = Bus(world)
    records = []
    steps = StepLogger("test-us39", records.append)
    clock = ChairClock(start)
    chair = ChairAgent(
        LockedStore(world.chair_store, world.lock),
        LockedStore(world.plans, world.lock),
        world,
        world.availability,
        world,
        clock=clock,
    )
    agents = {
        "matcher": MatcherAgent(world, world),
        "value": ValueAgent(world, world),
        "risk": RiskAgent(world, world),
        "auditor": AuditorAgent(world),
        "chair": chair,
    }
    timers = {name: RunnerTimer() for name in agents}
    runners = {
        name: AgentRunner(
            agent, world, bus, steps, deadline_s=AGENT_DEADLINES[name], fault_injection=enabled,
            clock=timers[name], sleep=timers[name].sleep,
        )
        for name, agent in agents.items()
    }
    stop = threading.Event()
    threads = [
        threading.Thread(target=consume, args=(bus, bus.subscribe(), runner.handle, stop), daemon=True)
        for runner in runners.values()
    ]

    def sweep():
        while not stop.is_set():
            for swept_task, outputs in chair.sweep():
                runners["chair"].publish_for_task(swept_task, outputs)
            stop.wait(0.01)

    threads.append(threading.Thread(target=sweep, daemon=True))
    for thread in threads:
        thread.start()
    bus.publish("ai.requests", make_envelope(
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
    ))

    def finished():
        return bool(stored(world, task["task_id"], "ai.results.final"))

    def settled():
        names = {"matcher", "value", "risk", "auditor"}
        return {record.get("agent") for record in records if record.get("status") in {
            "PUBLISHED", "INVALID_OUTPUT", "LATE_DROPPED",
        }} >= names - {"auditor"}

    def chair_state():
        with world.lock:
            return deepcopy(world.chair_store.tasks[task["task_id"]].get("chair") or {})

    def published(event_type):
        return {
            record.get("agent") for record in records
            if record.get("event_type") == event_type and record.get("status") == "PUBLISHED"
        }

    def answered(event_type):
        return {
            record.get("agent") for record in records
            if record.get("event_type") == event_type
            and record.get("status") in {"PUBLISHED", "INVALID_OUTPUT", "LATE_DROPPED"}
        }

    def opinions_recorded():
        state = chair_state()
        return state.get("phase") != "COLLECTING_OPINIONS" or set(state.get("opinions", {})) >= published(
            "debate.round.0.opinion"
        )

    def round_two_recorded():
        state = chair_state()
        if state.get("phase") != "COLLECTING_VOTES":
            return True
        challenged = {item["to_agent"] for item in state.get("challenges", [])}
        responders = {row.get("agent") for row in state.get("responses", {}).values()}
        return (
            answered("debate.round.2.vote") >= challenged
            and answered("debate.round.2.response") >= challenged
            and set(state.get("votes", {})) >= published("debate.round.2.vote")
            and responders >= published("debate.round.2.response")
        )

    wait_for(lambda: finished() or settled())
    wait_for(lambda: finished() or opinions_recorded())
    # Jump past the round-zero deadline only when an opinion agent really is missing (invalid or late). When all three
    # opinions arrived the chair may be a moment from leaving this phase, and jumping the clock then broke the debate.
    opinion_agents = {"matcher", "value", "risk"}
    if not finished() and chair_state().get("phase") == "COLLECTING_OPINIONS" and published(
            "debate.round.0.opinion") < opinion_agents:
        clock.advance(ROUND_ZERO_SECONDS + 1)
        wait_for(lambda: finished() or chair_state().get("phase") != "COLLECTING_OPINIONS")
    # Move the fake clock only after the chair is collecting votes AND has recorded every vote already published.
    # round_two_recorded() alone returns True while the chair is still before that phase.
    wait_for(lambda: finished() or chair_state().get("phase") == "COLLECTING_VOTES")
    wait_for(lambda: finished() or round_two_recorded())

    def someone_failed_round_two():
        challenged = {item["to_agent"] for item in chair_state().get("challenges", [])}
        return not (
            published("debate.round.2.vote") >= challenged
            and published("debate.round.2.response") >= challenged
        )

    if not finished() and chair_state().get("phase") == "COLLECTING_VOTES" and someone_failed_round_two():
        clock.advance(ROUND_TWO_SECONDS + 1)
    wait_for(finished)
    time.sleep(0.1)
    stop.set()
    for thread in threads:
        thread.join(timeout=2)
    finals = stored(world, task["task_id"], "ai.results.final")
    return {
        "task": task,
        "pool": pool,
        "world": world,
        "bus": bus,
        "records": records,
        "timers": timers,
        "final": finals[0]["payload"] if finals else None,
        "simulated_seconds": (clock() - start).total_seconds(),
    }


@pytest.fixture(scope="module")
def baseline():
    return run_debate()


@pytest.fixture(scope="module")
def invalid_matcher():
    return run_debate("invalid:matcher")


@pytest.fixture(scope="module")
def delayed_risk():
    return run_debate("delay:risk:30")


def statuses(run, agent):
    return [(record["event_type"], record["status"]) for record in run["records"] if record.get("agent") == agent]


def test_baseline_debate_has_every_agent_and_no_limitation(baseline):
    final = baseline["final"]
    assert baseline["bus"].errors == []
    assert final["missing_agents"] == []
    assert final["outcome"] in {"CONSENSUS", "RESOLVED_BY_RULE"}
    assert not any("partial" in item for item in final["limitations"])
    assert baseline["simulated_seconds"] == 0


def test_invalid_matcher_output_is_rejected_logged_and_never_stored(invalid_matcher):
    rejected = [
        record for record in invalid_matcher["records"]
        if record.get("agent") == "matcher" and record["status"] == "INVALID_OUTPUT"
    ]
    assert [record["event_type"] for record in rejected] == ["debate.round.0.opinion"]
    assert rejected[0]["error"] == "TASK_MISMATCH"
    assert ("TASK_MISMATCH", "payload.task_id is not this task") in rejected[0]["detail"]
    task_id = invalid_matcher["task"]["task_id"]
    assert [row for row in stored(invalid_matcher["world"], task_id) if row["producer"] == "agent-matcher"] == []
    with invalid_matcher["world"].lock:
        assert all(row["task_id"] == task_id for row in invalid_matcher["world"].rows)


def test_chair_continues_without_the_invalid_matcher_and_marks_the_result_partial(invalid_matcher):
    final = invalid_matcher["final"]
    assert invalid_matcher["bus"].errors == []
    assert final["missing_agents"] == ["matcher"]
    assert final["outcome"] == "PARTIAL"
    assert "No response or vote was received from matcher." in final["limitations"]
    assert "The recommendation is partial because these agents were missing: matcher." in final["limitations"]
    assert final["recommended_property_id"] in {item["property_id"] for item in invalid_matcher["pool"]["properties"]}
    challenges = stored(invalid_matcher["world"], invalid_matcher["task"]["task_id"], "debate.round.1.challenge")
    assert sorted(row["payload"]["to_agent"] for row in challenges) == ["auditor", "risk", "value"]
    assert invalid_matcher["simulated_seconds"] == ROUND_ZERO_SECONDS + 1


def test_delayed_risk_output_is_dropped_as_late_after_its_deadline(delayed_risk):
    assert delayed_risk["timers"]["risk"].slept == [30.0]
    assert statuses(delayed_risk, "risk") == [("debate.round.0.opinion", "LATE_DROPPED")]
    late = next(record for record in delayed_risk["records"] if record["status"] == "LATE_DROPPED")
    assert late["error"] == "took longer than 15s"
    task_id = delayed_risk["task"]["task_id"]
    assert [row for row in stored(delayed_risk["world"], task_id) if row["producer"] == "agent-risk"] == []


def test_chair_finishes_the_delayed_debate_within_sixty_seconds_as_partial(delayed_risk):
    final = delayed_risk["final"]
    assert delayed_risk["bus"].errors == []
    assert final["missing_agents"] == ["risk"]
    assert final["outcome"] == "PARTIAL"
    assert "No response or vote was received from risk." in final["limitations"]
    assert "The recommendation is partial because these agents were missing: risk." in final["limitations"]
    assert delayed_risk["simulated_seconds"] <= TASK_TIMEOUT_SECONDS
    assert delayed_risk["simulated_seconds"] == ROUND_ZERO_SECONDS + 1
    tally = final["vote_tally"]
    assert tally["KEEP"] + tally["SWITCH"] + tally["ABSTAIN"] == 3


def test_partial_results_stay_isolated_and_replay_exactly(invalid_matcher, delayed_risk):
    for run in (invalid_matcher, delayed_risk):
        task = run["task"]
        rows = [{**row, "producer": row["producer"]} for row in stored(run["world"], task["task_id"])]
        report = check_task(task, run["pool"], rows)
        assert report["violations"] == []
        assert report["replay"] == {"matches": True, "error": None, "differences": {}}


def test_quality_and_latency_effect_against_the_baseline(baseline, invalid_matcher, delayed_risk):
    base = baseline["final"]
    for run in (invalid_matcher, delayed_risk):
        final = run["final"]
        assert final["confidence"] < base["confidence"]
        assert run["simulated_seconds"] - baseline["simulated_seconds"] == ROUND_ZERO_SECONDS + 1
    assert base["recommended_property_id"] is not None


def test_fault_is_ignored_when_the_server_does_not_enable_injection():
    run = run_debate("delay:risk:30", enabled=False)
    assert run["timers"]["risk"].slept == []
    assert run["final"]["missing_agents"] == []
    assert run["simulated_seconds"] == 0


def test_delay_shorter_than_the_deadline_still_counts():
    run = run_debate("delay:risk:5")
    # the fault applies to every message the risk agent sends; a repeated challenge makes it send more than three
    slept = run["timers"]["risk"].slept
    assert set(slept) == {5.0} and len(slept) >= 3
    # a challenge the chair re-sends makes the risk agent answer again (at-least-once delivery; the recorder dedupes by
    # idempotency key), so ask for these three outcomes and nothing else, not for exactly one of each
    assert set(statuses(run, "risk")) == {
        ("debate.round.0.opinion", "PUBLISHED"),
        ("debate.round.2.response", "PUBLISHED"),
        ("debate.round.2.vote", "PUBLISHED"),
    }
    assert run["final"]["missing_agents"] == []


def test_invalid_auditor_vote_waits_for_the_round_two_deadline_and_is_partial():
    run = run_debate("invalid:auditor")
    final = run["final"]
    assert ("debate.round.2.response", "INVALID_OUTPUT") in statuses(run, "auditor")
    assert final["missing_agents"] == ["auditor"]
    assert final["outcome"] == "PARTIAL"
    assert run["simulated_seconds"] == ROUND_TWO_SECONDS + 1
