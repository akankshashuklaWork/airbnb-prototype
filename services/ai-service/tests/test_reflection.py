from __future__ import annotations

from copy import deepcopy

import pytest
import test_agents as matcher_fixtures
import test_risk_agent as risk_fixtures
from app.agents.matcher import WEIGHTS, MatcherAgent, matcher_checks
from app.agents.reflection import (
    CHECK_NAMES,
    Finding,
    action_finding,
    conflict_finding,
    hard_constraint_problems,
    reflect,
    reflection_enabled,
)
from app.agents.requirements import parse_rules
from app.agents.risk import RiskAgent, risk_checks
from app.harness.guard import ActionGuard
from app.harness.runner import AgentRunner, Context
from platform_kit import PermanentError
from platform_kit.steplog import StepLogger


def entry(property_id, score):
    return {"property_id": property_id, "score": score, "factors": {"only": score}}


def checks_failing(**failures):
    def run(ranking):
        ids = {item["property_id"] for item in ranking}
        found = []
        for name in CHECK_NAMES:
            offending = tuple(sorted(ids & set(failures.get(name, ()))))
            broken = name in failures and (offending or not failures[name])
            found.append(Finding(name, not broken, f"{name} note", offending))
        return found
    return run


RANKING = [entry("a", 0.9), entry("b", 0.8), entry("c", 0.7)]


def test_keep_when_all_five_checks_pass():
    ranking, record = reflect(RANKING, checks_failing())
    assert ranking == RANKING
    assert record["action"] == "KEEP" and record["cycles"] == 1
    assert [item["name"] for item in record["checks"]] == list(CHECK_NAMES)
    assert all(item["passed"] for item in record["checks"]) and "revision" not in record


def test_revise_drops_the_offending_properties_once_and_rechecks_all_five():
    ranking, record = reflect(RANKING, checks_failing(risk=["a"], constraint=["c"]))
    assert [item["property_id"] for item in ranking] == ["b"]
    assert record["action"] == "REVISE" and record["cycles"] == 1
    assert record["revision"]["dropped"] == ["a", "c"]
    assert [item["name"] for item in record["revision"]["checks"]] == list(CHECK_NAMES)
    assert all(item["passed"] for item in record["revision"]["checks"])
    assert "risk" in record["reason"] and "constraint" in record["reason"]


@pytest.mark.parametrize("failures, words", [
    ({"conflict": []}, "cannot be fixed"),
    ({"action": ["a"]}, "cannot be fixed"),
    ({"risk": []}, "cannot be fixed"),
    ({"risk": ["a", "b", "c"]}, "would leave no property"),
])
def test_reject_keeps_the_original_ranking_and_says_why(failures, words):
    ranking, record = reflect(RANKING, checks_failing(**failures))
    assert ranking == RANKING
    assert record["action"] == "REJECT" and record["cycles"] == 1
    assert words in record["reason"]


def test_reject_when_the_single_revision_still_fails():
    calls = []

    def run(ranking):
        calls.append([item["property_id"] for item in ranking])
        first = len(calls) == 1
        return [Finding(name, not (name == "risk"), "n", ("a",) if first and name == "risk" else ())
                for name in CHECK_NAMES]

    ranking, record = reflect(RANKING, run)
    assert calls == [["a", "b", "c"], ["b", "c"]]
    assert ranking == RANKING and record["action"] == "REJECT"
    assert "after one revision risk still failed" in record["reason"]


def test_the_checks_must_be_the_five_in_order():
    with pytest.raises(PermanentError, match="constraint, evidence, risk, conflict and action"):
        reflect(RANKING, lambda ranking: [Finding("constraint", True, "n")])


@pytest.mark.parametrize("value, expected", [(None, True), ("on", True), (" ON ", True), ("off", False)])
def test_the_switch_defaults_on(monkeypatch, value, expected):
    if value is None:
        monkeypatch.delenv("AI_REFLECTION", raising=False)
    else:
        monkeypatch.setenv("AI_REFLECTION", value)
    assert reflection_enabled() is expected


def test_an_unknown_switch_value_is_refused(monkeypatch):
    monkeypatch.setenv("AI_REFLECTION", "maybe")
    with pytest.raises(PermanentError, match="on or off"):
        reflection_enabled()


def test_hard_constraints_name_each_broken_requirement():
    requirements = {"city": "San Jose", "guests": 3, "property_types": ["HOUSE"], "min_rating": 4.5}
    good = {"city": " san jose ", "capacity": 4, "property_type": "house", "rating": 4.6}
    assert hard_constraint_problems(good, requirements) == []
    bad = {"city": "Austin", "capacity": 2, "property_type": "LOFT", "rating": 4.0}
    assert hard_constraint_problems(bad, requirements) == ["city", "capacity", "property_type", "min_rating"]
    assert hard_constraint_problems(bad, {}) == []
    with pytest.raises(PermanentError, match="min_rating"):
        hard_constraint_problems(good, {"min_rating": "abc"})


def test_conflict_and_action_findings():
    assert conflict_finding(RANKING).passed
    assert not conflict_finding([entry("a", 0.5), entry("a", 0.4)]).passed
    assert not conflict_finding([entry("a", 0.4), entry("b", 0.5)]).passed
    assert not conflict_finding([entry("a", 1.5)]).passed
    assert action_finding(RANKING, {"a", "b", "c"}).passed
    assert not action_finding([], {"a"}).passed
    outside = action_finding(RANKING, {"a", "b"})
    assert not outside.passed and "c" in outside.note


def matcher_run(pool, reflection=True):
    agent = MatcherAgent(matcher_fixtures.FakePoolReader(pool), reflection=reflection)
    ids = {item["property_id"] for item in pool["properties"]}
    task = {"task_id": matcher_fixtures.TASK_ID, "trace_id": matcher_fixtures.TRACE_ID,
            "pool_id": matcher_fixtures.POOL_ID, "state": "IN_DEBATE"}
    [output] = agent.handle(matcher_fixtures.parsed_event(pool), Context(task, ids, ActionGuard("matcher")))
    return output.payload


def budget_pool():
    item = matcher_fixtures.property_item
    return matcher_fixtures.pool_with([
        item("over", price=150, rating=5, amenities=["wifi", "kitchen"]),
        item("within", price=90, rating=3, amenities=[]),
        item("also-within", price=95, rating=2, amenities=[]),
    ], {"max_price_per_night": 100.0})


def test_matcher_revises_an_over_budget_top_choice():
    off = matcher_run(budget_pool(), reflection=False)
    on = matcher_run(budget_pool())
    assert off["top1"] == "over" and off["reflection"]["cycles"] == 0
    assert on["top1"] == "within" and on["confidence"] == on["ranking"][0]["score"]
    assert [item["property_id"] for item in on["ranking"]] == ["within", "also-within"]
    reflection = on["reflection"]
    assert reflection["action"] == "REVISE" and reflection["cycles"] == 1
    assert reflection["revision"]["dropped"] == ["over"]
    assert [item["name"] for item in reflection["checks"]] == list(CHECK_NAMES)
    assert {item["name"]: item["passed"] for item in reflection["checks"]}["risk"] is False
    assert all(item["passed"] for item in reflection["revision"]["checks"])


def test_matcher_keeps_when_the_top_choice_is_within_budget_or_no_budget_is_given():
    item = matcher_fixtures.property_item
    pool = matcher_fixtures.pool_with([item("a", price=90, amenities=["wifi", "kitchen"]), item("b", price=150)])
    assert matcher_run(pool)["reflection"]["action"] == "KEEP"
    no_budget = matcher_fixtures.pool_with(deepcopy(budget_pool()["properties"]), {"max_price_per_night": None})
    result = matcher_run(no_budget)
    assert result["reflection"]["action"] == "KEEP" and result["top1"] == "over"
    risk = next(check for check in result["reflection"]["checks"] if check["name"] == "risk")
    assert risk["note"] == "No budget was given, so no property is over budget."


def test_matcher_keeps_when_every_property_is_over_budget():
    item = matcher_fixtures.property_item
    pool = matcher_fixtures.pool_with([item("a", price=150), item("b", price=180)], {"max_price_per_night": 100.0})
    assert matcher_run(pool)["reflection"]["action"] == "KEEP"


def test_matcher_checks_catch_broken_constraints_and_unsupported_scores():
    pool = budget_pool()
    pool["properties"][1]["city"] = "Austin"
    ranking = [
        {"property_id": "within", "score": 0.5, "factors": {"price_fit": 0.35, "amenity_fit": 0.0, "rating_fit": 0.15}},
        {"property_id": "also-within", "score": 0.4, "factors": {"price_fit": 0.9, "amenity_fit": 0.0, "rating_fit": 0.1}},
    ]
    prices = {"within": 90, "also-within": 95}
    found = {item.name: item for item in matcher_checks(ranking, pool, {"within", "also-within"}, WEIGHTS, 100.0, prices)}
    assert found["constraint"].property_ids == ("within",)
    assert found["evidence"].property_ids == ("also-within",)
    assert found["risk"].passed and found["conflict"].passed and found["action"].passed


def test_a_revised_matcher_opinion_passes_the_harness_checks():
    pool = budget_pool()
    agent = MatcherAgent(matcher_fixtures.FakePoolReader(pool))
    publisher = matcher_fixtures.FakePublisher()
    steps = []
    runner = AgentRunner(agent, matcher_fixtures.FakeLookup(pool), publisher, StepLogger("agent-matcher", steps.append),
                         deadline_s=15)
    runner.handle(matcher_fixtures.parsed_event(pool))
    [(_, envelope)] = publisher.sent
    assert envelope["payload"]["reflection"]["action"] == "REVISE"
    assert [step["status"] for step in steps] == ["PUBLISHED"]


def risk_run(pool, features, reflection=True):
    return risk_fixtures.run_direct(pool, features, reflection=reflection)[0].payload


def test_risk_runs_the_five_checks_and_keeps_a_clean_ranking():
    pool = risk_fixtures.pool_with([risk_fixtures.property_item("property-1"),
                                    risk_fixtures.property_item("property-2", price=120)])
    result = risk_run(pool, [risk_fixtures.feature_item("property-1"), risk_fixtures.feature_item("property-2")])
    assert result["reflection"]["action"] == "KEEP" and result["reflection"]["cycles"] == 1
    assert [item["name"] for item in result["reflection"]["checks"]] == list(CHECK_NAMES)


def test_risk_drops_a_property_that_breaks_a_hard_requirement():
    properties = [risk_fixtures.property_item("property-1"), risk_fixtures.property_item("property-2")]
    properties[0] |= {"city": "Austin"}
    properties[1] |= {"city": "San Jose"}
    pool = risk_fixtures.pool_with(properties, {"city": "San Jose"})
    features = [risk_fixtures.feature_item("property-1"), risk_fixtures.feature_item("property-2", response_rate=50.0)]
    off = risk_run(pool, features, reflection=False)
    on = risk_run(pool, features)
    assert off["top1"] == "property-1"
    assert on["top1"] == "property-2" and [item["property_id"] for item in on["ranking"]] == ["property-2"]
    assert on["reflection"]["action"] == "REVISE" and on["reflection"]["revision"]["dropped"] == ["property-1"]
    assert on["confidence"] == on["ranking"][0]["confidence"]
    assert "property-2" in on["reasons"][0]


def test_risk_checks_catch_tampered_signals_and_flags():
    pool = risk_fixtures.pool_with([risk_fixtures.property_item("property-1"),
                                    risk_fixtures.property_item("property-2", price=120)])
    result = risk_run(pool, [risk_fixtures.feature_item("property-1"),
                             risk_fixtures.feature_item("property-2", response_rate=50.0)])
    ranking = deepcopy(result["ranking"])
    assert risk_checks(ranking, pool, {"property-1", "property-2"})[1].passed
    ranking[0]["factors"] = {name: 0.5 for name in ranking[0]["factors"]}
    ranking[1]["flags"] = []
    found = {item.name: item for item in risk_checks(ranking, pool, {"property-1", "property-2"})}
    assert found["evidence"].property_ids == (ranking[0]["property_id"],)
    assert found["risk"].property_ids == (ranking[1]["property_id"],)
    flagged_first = deepcopy(result["ranking"])[::-1]
    for index, item in enumerate(flagged_first):
        item["score"] = [0.9, 0.8][index]
    found = {item.name: item for item in risk_checks(flagged_first, pool, {"property-1", "property-2"})}
    assert found["risk"].property_ids == (flagged_first[0]["property_id"],)


def test_a_risk_opinion_always_passes_the_harness_checks_with_reflection():
    pool = risk_fixtures.pool_with([risk_fixtures.property_item("property-1")])
    reader = risk_fixtures.FakeRiskDataReader(pool, [risk_fixtures.feature_item("property-1")])
    publisher = risk_fixtures.FakePublisher()
    steps = []
    runner = AgentRunner(RiskAgent(reader), risk_fixtures.FakeLookup(pool), publisher,
                         StepLogger("agent-risk", steps.append), deadline_s=15)
    runner.handle(risk_fixtures.parsed_event(pool))
    [(_, envelope)] = publisher.sent
    assert envelope["payload"]["reflection"]["action"] == "KEEP"
    assert [step["status"] for step in steps] == ["PUBLISHED"]


def test_risk_reflection_drops_a_listing_of_another_type_for_a_house_request():
    requirements = parse_rules(
        "A house in San Jose for 2 guests from Feb 5, 2027 to Feb 7, 2027, under $250 a night, "
        "with parking and a kitchen"
    ).requirements
    assert requirements.property_types == ["HOUSE"]
    listing = {"city": "San Jose", "capacity": 4, "rating": 4.8}
    condo = risk_fixtures.property_item("condo-japantown", price=168, amenities=["parking", "kitchen"]) | listing | {
        "property_type": "CONDO"}
    house = risk_fixtures.property_item("house-willow-glen", price=210, amenities=["parking", "kitchen"],
                                        host_id="host-2") | listing | {"property_type": "HOUSE"}
    pool = risk_fixtures.pool_with([condo, house], {
        "city": requirements.city,
        "guests": requirements.guests,
        "property_types": requirements.property_types,
        "required_amenities": requirements.required_amenities,
    })
    features = [
        risk_fixtures.feature_item("condo-japantown"),
        risk_fixtures.feature_item("house-willow-glen", host_id="host-2", host_cancel_rate=0.4),
    ]

    off = risk_run(pool, features, reflection=False)
    on = risk_run(pool, features)

    assert off["top1"] == "condo-japantown"
    assert [item["property_id"] for item in off["ranking"]] == ["condo-japantown", "house-willow-glen"]
    assert on["top1"] == "house-willow-glen"
    assert [item["property_id"] for item in on["ranking"]] == ["house-willow-glen"]
    assert on["reflection"]["action"] == "REVISE"
    assert on["reflection"]["revision"]["dropped"] == ["condo-japantown"]
    first_pass = {item["name"]: item for item in on["reflection"]["checks"]}
    assert first_pass["constraint"]["passed"] is False
    assert "condo-japantown" in first_pass["constraint"]["note"]
    assert all(item["passed"] for item in on["reflection"]["revision"]["checks"])
    assert on["ranking"][0]["flags"] == ["repeated_host_cancellations"]
