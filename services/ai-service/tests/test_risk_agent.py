from __future__ import annotations

from copy import deepcopy

import pytest
from app.agents.risk import RiskAgent, flags_match_signals_check
from app.agents.run_risk import INPUT_TOPICS
from app.harness.guard import ActionGuard
from app.harness.runner import AgentRunner, Context
from event_contracts import make_envelope
from platform_kit import PermanentError
from platform_kit.steplog import StepLogger

TASK_ID = "task-us27"
TRACE_ID = "trace-us27-1234"
POOL_ID = "pool-us27"


class FakeRiskDataReader:
    def __init__(self, pool, features):
        self.pool = deepcopy(pool)
        self.features = deepcopy(features)
        self.feature_reads = []

    def get_pool(self, pool_id):
        return deepcopy(self.pool) if pool_id == POOL_ID else None

    def get_features(self, property_ids):
        self.feature_reads.append(list(property_ids))
        return deepcopy(self.features)


class FakeLookup:
    def __init__(self, pool):
        self.pool = pool

    def task_by_trace(self, trace_id):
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


def property_item(property_id="property-1", *, price=100, amenities=None, host_id="host-1"):
    return {
        "property_id": property_id,
        "host_id": host_id,
        "nightly_price": price,
        "amenities": list(amenities if amenities is not None else ["wifi", "kitchen"]),
    }


def feature_item(property_id="property-1", *, host_id="host-1", **overrides):
    return {
        "property_id": property_id,
        "host_id": host_id,
        "host_cancel_rate": 0.02,
        "host_stay_count": 20,
        "cleanliness_complaint_rate": 0.02,
        "cleanliness_review_count": 20,
        "response_rate": 95.0,
        "response_time": 60,
    } | overrides


def pool_with(properties=None, requirements=None):
    properties = list(properties or [])
    requirements = {"required_amenities": ["wifi"]} | (requirements or {})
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


def run_direct(pool, features, reflection=True):
    reader = FakeRiskDataReader(pool, features)
    property_ids = {item["property_id"] for item in pool["properties"]}
    context = Context(
        {"task_id": TASK_ID, "trace_id": TRACE_ID, "pool_id": POOL_ID, "state": "IN_DEBATE"},
        property_ids,
        ActionGuard("risk"),
    )
    return RiskAgent(reader, reflection=reflection).handle(parsed_event(pool), context)


@pytest.mark.parametrize(
    ("feature_overrides", "expected_flag"),
    [
        ({"host_cancel_rate": 0.10, "host_stay_count": 5}, "repeated_host_cancellations"),
        ({"cleanliness_complaint_rate": 0.10, "cleanliness_review_count": 5}, "cleanliness_complaints"),
        ({"response_rate": 79.99}, "unresponsive_host"),
        ({"response_time": 1441}, "unresponsive_host"),
    ],
)
def test_host_and_review_thresholds_flag_only_the_triggered_signal(feature_overrides, expected_flag):
    pool = pool_with([property_item()])
    [output] = run_direct(pool, [feature_item(**feature_overrides)])
    [ranked] = output.payload["ranking"]
    assert ranked["flags"] == [expected_flag]
    assert {signal["name"]: signal["status"] for signal in ranked["signals"]}[expected_flag] == "FLAGGED"


@pytest.mark.parametrize(
    ("feature_overrides", "signal_name"),
    [
        ({"host_cancel_rate": 0.0999, "host_stay_count": 5}, "repeated_host_cancellations"),
        ({"cleanliness_complaint_rate": 0.0999, "cleanliness_review_count": 5}, "cleanliness_complaints"),
        ({"response_rate": 80.0}, "unresponsive_host"),
        ({"response_time": 1440}, "unresponsive_host"),
    ],
)
def test_host_and_review_values_below_or_at_threshold_are_not_flagged(feature_overrides, signal_name):
    pool = pool_with([property_item()])
    [output] = run_direct(pool, [feature_item(**feature_overrides)])
    [ranked] = output.payload["ranking"]
    assert signal_name not in ranked["flags"]
    assert {signal["name"]: signal["status"] for signal in ranked["signals"]}[signal_name] == "CLEAR"


def test_cleanliness_and_cancellation_rates_need_five_observations():
    pool = pool_with([property_item()])
    [output] = run_direct(
        pool,
        [feature_item(host_cancel_rate=0.8, host_stay_count=4, cleanliness_complaint_rate=0.8,
                      cleanliness_review_count=4)],
    )
    [ranked] = output.payload["ranking"]
    statuses = {signal["name"]: signal["status"] for signal in ranked["signals"]}
    assert statuses["repeated_host_cancellations"] == "INSUFFICIENT_DATA"
    assert statuses["cleanliness_complaints"] == "INSUFFICIENT_DATA"
    assert ranked["confidence"] == pytest.approx(0.6)


def test_missing_requested_amenities_are_flagged_and_present_amenities_are_clear():
    missing_pool = pool_with([property_item(amenities=["kitchen"])])
    [missing_output] = run_direct(missing_pool, [feature_item()])
    [missing_ranked] = missing_output.payload["ranking"]
    assert "missing_requested_amenities" in missing_ranked["flags"]
    assert "wifi" in next(
        signal["evidence"] for signal in missing_ranked["signals"]
        if signal["name"] == "missing_requested_amenities"
    )
    clear_pool = pool_with([property_item(amenities=["WIFI", "kitchen"])])
    [clear_output] = run_direct(clear_pool, [feature_item()])
    [clear_ranked] = clear_output.payload["ranking"]
    assert "missing_requested_amenities" not in clear_ranked["flags"]


@pytest.mark.parametrize(
    ("prices", "property_id", "should_flag"),
    [
        ([100, 100, 201], "property-3", True),
        ([100, 100, 50], "property-3", False),
        ([100, 100, 49], "property-3", True),
    ],
)
def test_unusual_price_uses_strict_half_to_double_pool_median(prices, property_id, should_flag):
    properties = [property_item(f"property-{index}", price=price) for index, price in enumerate(prices, 1)]
    features = [feature_item(f"property-{index}") for index in range(1, len(properties) + 1)]
    [output] = run_direct(pool_with(properties), features)
    ranked = next(item for item in output.payload["ranking"] if item["property_id"] == property_id)
    assert ("unusual_nightly_price" in ranked["flags"]) is should_flag


def test_risk_ranking_is_deterministic_scored_with_equal_factors_and_contains_signal_evidence():
    pool = pool_with([
        property_item("property-2", amenities=["wifi"]),
        property_item("property-1", amenities=["wifi", "kitchen"]),
    ])
    features = [
        feature_item("property-2", host_cancel_rate=0.15, host_stay_count=10),
        feature_item("property-1"),
    ]
    first = run_direct(pool, features)
    second = run_direct(pool, features)
    assert first == second
    [output] = first
    ranking = output.payload["ranking"]
    assert ranking[0]["property_id"] == "property-1"
    assert ranking[1]["flags"] == ["repeated_host_cancellations"]
    assert all(sum(item["factors"].values()) == item["score"] for item in ranking)
    assert all(0 <= item["score"] <= 1 for item in ranking)
    assert output.payload["confidence"] == 1


def test_empty_pool_does_not_read_features_or_publish_an_opinion():
    pool = pool_with()
    reader = FakeRiskDataReader(pool, [])
    context = Context(
        {"task_id": TASK_ID, "trace_id": TRACE_ID, "pool_id": POOL_ID},
        set(),
        ActionGuard("risk"),
    )
    assert RiskAgent(reader).handle(parsed_event(pool), context) == []
    assert reader.feature_reads == []


@pytest.mark.parametrize(
    ("features", "error"),
    [
        ([feature_item(host_cancel_rate=float("nan"))], "host_cancel_rate"),
        ([feature_item(host_cancel_rate=True)], "host_cancel_rate"),
        ([feature_item(response_rate=101)], "response_rate"),
        ([feature_item(host_stay_count=-1)], "host_stay_count"),
        ([feature_item(host_id="host-2")], "different host"),
    ],
)
def test_missing_or_invalid_feature_data_fails_explicitly(features, error):
    pool = pool_with([property_item()])
    with pytest.raises(PermanentError, match=error):
        run_direct(pool, features)


def test_a_property_with_no_feature_document_is_still_scored_from_amenities_and_price():
    pool = pool_with([property_item(), property_item("property-2", amenities=["kitchen"])])
    [output] = run_direct(pool, [feature_item()])
    ranked = {item["property_id"]: item for item in output.payload["ranking"]}
    new = ranked["property-2"]
    statuses = {signal["name"]: signal["status"] for signal in new["signals"]}
    assert statuses == {
        "repeated_host_cancellations": "INSUFFICIENT_DATA",
        "cleanliness_complaints": "INSUFFICIENT_DATA",
        "missing_requested_amenities": "FLAGGED",
        "unusual_nightly_price": "CLEAR",
        "unresponsive_host": "INSUFFICIENT_DATA",
    }
    assert new["flags"] == ["missing_requested_amenities"]
    assert new["confidence"] == 0.4
    assert set(new["factors"]) == {"missing_requested_amenities", "unusual_nightly_price"}
    assert ranked["property-1"]["confidence"] == 1


def test_risk_agent_reads_the_feature_store_and_never_subscribes_to_peer_opinions():
    pool = pool_with([property_item()])
    reader = FakeRiskDataReader(pool, [feature_item()])
    agent = RiskAgent(reader)
    assert INPUT_TOPICS == ("ai.requests", "debate.round.1")
    assert "debate.round.0" not in INPUT_TOPICS
    assert "debate.round.0.opinion" not in agent.input_events
    context = Context(
        {"task_id": TASK_ID, "trace_id": TRACE_ID, "pool_id": POOL_ID},
        {"property-1"},
        ActionGuard("risk"),
    )
    agent.handle(parsed_event(pool), context)
    assert reader.feature_reads == [["property-1"]]


def test_harness_publishes_a_valid_risk_opinion():
    pool = pool_with([property_item()])
    agent = RiskAgent(FakeRiskDataReader(pool, [feature_item()]))
    publisher = FakePublisher()
    steps = []
    runner = AgentRunner(
        agent,
        FakeLookup(pool),
        publisher,
        StepLogger("agent-risk", steps.append),
        deadline_s=15.0,
    )
    runner.handle(parsed_event(pool))
    [(topic, envelope)] = publisher.sent
    assert topic == "debate.round.0"
    assert envelope["event_type"] == "debate.round.0.opinion"
    assert envelope["payload"]["agent"] == "risk"
    assert [step["status"] for step in steps] == ["PUBLISHED"]


def test_the_reflection_check_is_computed_and_notices_flags_that_do_not_match_the_signals():
    flagged = {"name": "unresponsive_host", "status": "FLAGGED"}
    clear = {"name": "unusual_nightly_price", "status": "CLEAR"}
    good = [{"flags": ["unresponsive_host"], "signals": [flagged, clear]}]
    bad = good + [{"flags": [], "signals": [flagged, clear]}]
    assert flags_match_signals_check(good)["passed"] is True
    failed = flags_match_signals_check(bad)
    assert failed["passed"] is False and failed["name"] == "risk_flags_match_signal_status"
    pool = pool_with([property_item("property-1"), property_item("property-2", amenities=["kitchen"])])
    [output] = run_direct(pool, [feature_item("property-1"), feature_item("property-2")], reflection=False)
    check = flags_match_signals_check(output.payload["ranking"])
    assert output.payload["reflection"] == {"cycles": 0, "checks": [check], "action": "KEEP"}
