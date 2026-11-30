from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

import pytest
from app.agents.matcher import MatcherAgent
from app.agents.pool_access import factors_sum_check
from app.agents.run_matcher import INPUT_TOPICS as MATCHER_TOPICS
from app.agents.run_value import INPUT_TOPICS as VALUE_TOPICS
from app.agents.value import ValueAgent
from app.harness.guard import ActionGuard
from app.harness.runner import AgentRunner, Context
from app.harness.validation import InvalidOutput, check_output
from event_contracts import make_envelope, sample_envelope
from platform_kit import PermanentError
from platform_kit.steplog import StepLogger

TASK_ID = "task-us26"
TRACE_ID = "trace-us26-1234"
POOL_ID = "pool-us26"


class FakePoolReader:
    def __init__(self, pool):
        self.pool = pool

    def get(self, pool_id):
        return deepcopy(self.pool) if pool_id == POOL_ID else None


class FakeLookup:
    def __init__(self, pool):
        self.pool = pool
        self.calls = 0

    def task_by_trace(self, trace_id):
        self.calls += 1
        if trace_id != TRACE_ID:
            return None
        return {"task_id": TASK_ID, "trace_id": TRACE_ID, "pool_id": POOL_ID, "state": "IN_DEBATE"}

    def pool_ids(self, pool_id):
        return {item["property_id"] for item in self.pool["properties"]} if pool_id == POOL_ID else set()


class FakePublisher:
    def __init__(self):
        self.sent = []

    def publish(self, topic, envelope):
        self.sent.append((topic, envelope))


def property_item(
    property_id="property-1",
    *,
    city="San Jose",
    property_type="APARTMENT",
    price=100,
    capacity=4,
    rating=5,
    review_count=20,
    amenities=None,
):
    return {
        "property_id": property_id,
        "city": city,
        "property_type": property_type,
        "nightly_price": price,
        "capacity": capacity,
        "rating": rating,
        "review_count": review_count,
        "amenities": list(amenities or []),
    }


def pool_with(properties=None, requirements=None):
    properties = list(properties or [])
    requirements = {
        "city": "San Jose",
        "check_in": "2099-05-10",
        "check_out": "2099-05-13",
        "guests": 2,
        "max_price_per_night": 200.0,
        "min_rating": None,
        "required_amenities": ["wifi", "kitchen"],
        "property_types": [],
        "soft_preferences": [],
    } | (requirements or {})
    return {
        "pool_id": POOL_ID,
        "task_id": TASK_ID,
        "trace_id": TRACE_ID,
        "requirements": requirements,
        "properties": properties,
    }


def parsed_event(pool):
    payload = {
        "task_id": TASK_ID,
        "requirements": pool["requirements"],
        "pool_id": POOL_ID,
        "pool_size": len(pool["properties"]),
        "parser": {},
        "warnings": [],
    }
    return make_envelope(
        "ai.requests.parsed",
        "ai_task",
        TASK_ID,
        payload,
        actor_id="agent-parser",
        idempotency_key=f"parsed-{TASK_ID}",
        trace_id=TRACE_ID,
    )


def run_direct(agent_type, pool):
    agent = agent_type(FakePoolReader(pool))
    ids = {item["property_id"] for item in pool["properties"]}
    context = Context(
        {"task_id": TASK_ID, "trace_id": TRACE_ID, "pool_id": POOL_ID, "state": "IN_DEBATE"},
        ids,
        ActionGuard(agent.name),
    )
    return agent.handle(parsed_event(pool), context)


def test_matcher_is_deterministic_explains_weighted_factors_and_honors_hard_constraints():
    pool = pool_with([
        property_item("p1", amenities=["wifi", "kitchen"]),
        property_item("p2", price=80, amenities=["wifi"], property_type="HOUSE"),
        property_item("p3", capacity=1, amenities=["wifi", "kitchen"]),
        property_item("p4", city="Austin", amenities=["wifi", "kitchen"]),
        property_item("p5", rating=4.0, amenities=["wifi", "kitchen"]),
    ], {"property_types": ["APARTMENT"], "min_rating": 4.5})
    first = run_direct(MatcherAgent, pool)
    second = run_direct(MatcherAgent, pool)
    assert first == second
    [output] = first
    assert output.payload["top1"] == "p1"
    assert [item["property_id"] for item in output.payload["ranking"]] == ["p1"]
    ranking = output.payload["ranking"][0]
    assert ranking["score"] == 1
    assert sum(ranking["factors"].values()) == ranking["score"]
    assert output.payload["confidence"] == ranking["score"]


def test_matcher_uses_pool_relative_price_when_no_budget_is_provided():
    pool = pool_with([
        property_item("p1", price=100, amenities=["wifi", "kitchen"]),
        property_item("p2", price=200, amenities=["wifi", "kitchen"]),
    ], {"max_price_per_night": None})
    [output] = run_direct(MatcherAgent, pool)
    assert [item["property_id"] for item in output.payload["ranking"]] == ["p1", "p2"]
    assert output.payload["ranking"][0]["score"] - output.payload["ranking"][1]["score"] == pytest.approx(0.175)


def test_rankings_are_capped_at_ten_and_break_score_ties_by_property_id():
    pool = pool_with([
        property_item(f"p{index:02}", amenities=["wifi", "kitchen"])
        for index in reversed(range(12))
    ])
    [output] = run_direct(ValueAgent, pool)
    assert [item["property_id"] for item in output.payload["ranking"]] == [f"p{index:02}" for index in range(10)]


def test_value_ranking_can_differ_from_matcher_and_its_factors_sum_to_score():
    pool = pool_with([
        property_item("p1", price=100, rating=5, review_count=0, amenities=["wifi"]),
        property_item("p2", price=200, rating=5, review_count=5, amenities=["wifi", "kitchen"]),
    ], {"required_amenities": ["wifi"]})
    [matcher] = run_direct(MatcherAgent, pool)
    [value] = run_direct(ValueAgent, pool)
    assert matcher.payload["top1"] == "p1"
    assert value.payload["top1"] == "p2"
    for output in (matcher, value):
        assert all(sum(item["factors"].values()) == item["score"] for item in output.payload["ranking"])


def test_empty_or_incomplete_pool_does_not_publish_an_opinion():
    assert run_direct(MatcherAgent, pool_with()) == []
    assert run_direct(ValueAgent, pool_with(requirements={"city": None})) == []


def test_pool_scope_mismatch_and_invalid_listing_data_fail_explicitly():
    pool = pool_with([property_item()])
    agent = MatcherAgent(FakePoolReader(pool))
    context = Context(
        {"task_id": "another-task", "trace_id": TRACE_ID, "pool_id": POOL_ID},
        {"property-1"},
        ActionGuard(agent.name),
    )
    with pytest.raises(PermanentError, match="task_id"):
        agent.handle(parsed_event(pool), context)
    bad_pool = pool_with([property_item(price=float("nan"))])
    with pytest.raises(PermanentError, match="nightly_price"):
        run_direct(ValueAgent, bad_pool)


@pytest.mark.parametrize("agent_type", [MatcherAgent, ValueAgent])
def test_harness_publishes_only_valid_round_zero_opinions(agent_type):
    pool = pool_with([property_item(amenities=["wifi", "kitchen"])])
    agent = agent_type(FakePoolReader(pool))
    lookup = FakeLookup(pool)
    publisher = FakePublisher()
    runner = AgentRunner(
        agent,
        lookup,
        publisher,
        StepLogger(f"agent-{agent.name}", lambda entry: None),
        deadline_s=15,
    )
    runner.handle(parsed_event(pool))
    [(topic, envelope)] = publisher.sent
    assert topic == "debate.round.0"
    assert envelope["event_type"] == "debate.round.0.opinion"
    assert envelope["payload"]["agent"] == agent.name
    assert all(
        sum(item["factors"].values()) == item["score"]
        for item in envelope["payload"]["ranking"]
    )


def test_round_zero_agents_subscribe_to_parsed_requests_with_separate_consumer_groups():
    matcher = MatcherAgent(FakePoolReader(pool_with()))
    value = ValueAgent(FakePoolReader(pool_with()))
    assert MATCHER_TOPICS == VALUE_TOPICS == ("ai.requests", "debate.round.1")
    assert "debate.round.0" not in MATCHER_TOPICS
    assert matcher.input_events == value.input_events == frozenset({"ai.requests.parsed", "debate.round.1.challenge"})
    assert f"agent-{matcher.name}" != f"agent-{value.name}"
    opinion = sample_envelope("debate.round.0.opinion", trace_id=TRACE_ID)
    lookup = FakeLookup(pool_with())
    publisher = FakePublisher()
    runner = AgentRunner(matcher, lookup, publisher, StepLogger("agent-matcher", lambda entry: None), deadline_s=15)
    runner.handle(opinion)
    assert lookup.calls == 0
    assert publisher.sent == []


@pytest.mark.parametrize("agent_type", [MatcherAgent, ValueAgent])
def test_peer_opinion_data_does_not_change_an_agent_output(agent_type):
    pool = pool_with([
        property_item("p1", amenities=["wifi", "kitchen"]),
        property_item("p2", price=120, amenities=["wifi"]),
    ])
    baseline = run_direct(agent_type, pool)
    with_peer_opinions = {**pool, "peer_opinions": [{"agent": "other", "top1": "p2", "score": 1.0}]}
    assert run_direct(agent_type, with_peer_opinions) == baseline


def test_output_validator_rejects_factors_that_do_not_sum_to_score():
    pool = pool_with([property_item(amenities=["wifi", "kitchen"])])
    [output] = run_direct(MatcherAgent, pool)
    payload = {"task_id": TASK_ID, **output.payload}
    envelope = make_envelope(
        output.event_type,
        "ai_task",
        TASK_ID,
        payload,
        actor_id="agent-matcher",
        idempotency_key="bad-factor-sum",
        trace_id=TRACE_ID,
    )
    envelope["payload"]["ranking"][0]["factors"]["price_fit"] += 0.01
    with pytest.raises(InvalidOutput) as error:
        check_output(
            envelope,
            task={"task_id": TASK_ID, "trace_id": TRACE_ID, "pool_id": POOL_ID},
            pool_ids={"property-1"},
            agent="matcher",
        )
    assert "FACTOR_SUM" in error.value.codes


def test_value_agent_differs_on_at_least_thirty_percent_of_seeded_benchmark_requests():
    root = Path(__file__).resolve().parents[3]
    request_data = json.loads((root / "evaluation/data/requests.json").read_text())
    property_data = json.loads((root / "evaluation/data/property_pool.json").read_text())
    assert request_data["dataset_id"] == property_data["dataset_id"]
    assert len(request_data["requests"]) == 50
    assert len(property_data["properties"]) == 200
    disagreements = 0
    for request in request_data["requests"]:
        requirements = request["constraints"]
        selected = [
            item for item in property_data["properties"]
            if item["city"] == requirements["city"] and item["max_guests"] >= requirements["guests"]
        ]
        selected.sort(key=lambda item: (-item["rating"], item["nightly_price"], item["property_id"]))
        properties = [
            property_item(
                item["property_id"],
                city=item["city"],
                property_type=item["property_type"],
                price=item["nightly_price"],
                capacity=item["max_guests"],
                rating=item["rating"],
                review_count=item["review_count"],
                amenities=item["amenities"],
            )
            for item in selected[:40]
        ]
        assert properties
        pool = pool_with(properties, requirements)
        [matcher] = run_direct(MatcherAgent, pool)
        [value] = run_direct(ValueAgent, pool)
        disagreements += matcher.payload["top1"] != value.payload["top1"]
    rate = disagreements / len(request_data["requests"])
    print(
        f"dataset_id={request_data['dataset_id']} request cases={len(request_data['requests'])} "
        f"top1 disagreements={disagreements} rate={rate:.3f}"
    )
    assert rate >= 0.30


def test_the_reflection_check_is_computed_and_reports_a_ranking_whose_factors_do_not_add_up():
    good = [{"property_id": "p1", "score": 0.6, "factors": {"a": 0.25, "b": 0.35}}]
    bad = good + [{"property_id": "p2", "score": 0.5, "factors": {"a": 0.25, "b": 0.35}}]
    assert factors_sum_check(good)["passed"] is True
    failed = factors_sum_check(bad)
    assert failed["passed"] is False and failed["name"] == "weighted_factors_sum_to_score"
    pool = pool_with([property_item("p1"), property_item("p2", price=80)])
    for make in (lambda reader: MatcherAgent(reader, reflection=False), ValueAgent):
        agent = make(FakePoolReader(pool))
        context = Context({"task_id": TASK_ID, "trace_id": TRACE_ID, "pool_id": POOL_ID, "state": "IN_DEBATE"},
                          {"p1", "p2"}, ActionGuard(agent.name))
        output = agent.handle(parsed_event(pool), context)[0].payload
        assert output["reflection"] == {"cycles": 0, "checks": [factors_sum_check(output["ranking"])], "action": "KEEP"}
