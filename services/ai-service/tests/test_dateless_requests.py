"""Requests without exact dates (the brief's own example has none) and the short ways of writing them."""
from __future__ import annotations

from datetime import date

import pytest
from app.agents.parser import NO_DATES, ParserAgent
from app.agents.requirements import parse_rules
from app.harness.guard import ActionGuard
from app.harness.runner import Context, Output, output_idempotency_key

BRIEF = ("I need a two-night stay in San Jose for two people, under $250 per night, "
         "with parking and a kitchen")


def upcoming(month: int, day: int) -> date:
    today = date.today()
    this_year = date(today.year, month, day)
    return this_year if this_year >= today else date(today.year + 1, month, day)


def test_the_briefs_example_reads_the_stay_length_and_has_no_problems():
    result = parse_rules(BRIEF)
    r = result.requirements
    assert (r.city, r.guests, r.nights, r.max_price_per_night) == ("San Jose", 2, 2, 250.0)
    assert r.check_in is None and r.check_out is None
    assert r.required_amenities == ["kitchen", "parking"]
    assert result.warnings == [] and result.search_blocked is False


def test_the_short_form_reads_the_leading_city_and_assumes_the_next_such_dates():
    result = parse_rules("San Jose, 2 guests, Dec 15 to Dec 17, under $250 per night, parking and kitchen")
    r = result.requirements
    expected = upcoming(12, 15)
    assert (r.city, r.guests, r.max_price_per_night) == ("San Jose", 2, 250.0)
    assert (r.check_in, r.check_out, r.nights) == (expected, date(expected.year, 12, 17), 2)
    assert result.warnings == [f"No year was given for the dates, so {expected.year} was assumed."]
    assert result.search_blocked is False


def test_assumed_dates_that_cross_new_year_end_in_the_following_year():
    r = parse_rules("A place in Rome for 2 guests from Dec 30 to Jan 2").requirements
    assert (r.check_out.year, r.nights) == (r.check_in.year + 1, 3)


def test_assumed_dates_that_are_backwards_are_refused_not_stretched():
    result = parse_rules("A place in Rome for 2 guests from Dec 20 to Dec 15")
    assert result.requirements.check_in is None and result.search_blocked is True
    assert "The requested stay must be between 1 and 30 nights." in result.warnings


def test_a_written_year_adds_no_assumption_note():
    result = parse_rules("A place in Rome for 2 guests from May 10 to May 12, 2099")
    assert result.warnings == []


@pytest.mark.parametrize("text", ["Looking, 2 guests", "December, 2 guests", "Please, two people"])
def test_the_short_form_does_not_invent_a_city(text):
    assert parse_rules(text).requirements.city is None


def test_a_price_that_is_not_per_night_is_reported_instead_of_silently_dropped():
    result = parse_rules("A place in Rome for 2 guests under $250")
    assert result.requirements.max_price_per_night is None
    assert any(warning.startswith("No price limit was applied") for warning in result.warnings)
    assert parse_rules("A place in Rome for 2 guests under $900 total").warnings == []


def test_the_parser_agent_says_availability_is_not_checked_when_there_are_no_dates():
    class Search:
        def search(self, requirements):
            return [{"property_id": "property-1"}]

    class Store:
        def save(self, pool):
            return pool

    ctx = Context({}, set(), ActionGuard("parser"))
    envelope = {"trace_id": "trace-12345678", "payload": {"task_id": "task-1", "request_text": BRIEF}}
    [output] = ParserAgent(Search(), Store()).handle(envelope, ctx)
    assert output.payload["warnings"] == [NO_DATES] and output.payload["pool_size"] == 1


def test_a_debate_without_dates_recommends_a_place_and_says_availability_was_not_checked():
    from test_chair import TASK_ID, TRACE, envelope, opinion_event, parsed_event, publish, rig

    requirements = {"city": "San Jose", "guests": 2, "check_in": None, "check_out": None, "nights": 2}
    agent, store, plans, evidence, availability, clock, ctx, pool_doc = rig(requirements=requirements)
    agent.handle(parsed_event(pool_doc, clock.now), ctx)
    for name in ("matcher", "risk", "value"):
        key, event = opinion_event(name, clock.now)
        evidence.add(TASK_ID, TRACE, key, event["event_type"], event["payload"])
        challenges = agent.handle(event, ctx)
    publish(agent, store, evidence, challenges)
    final = []
    for challenge in store.get(TASK_ID)["chair"]["challenges"]:
        name, refs = challenge["to_agent"], challenge["evidence_refs"]
        for output in (
            Output("debate.round.2.response", {"round": 2, "challenge_id": challenge["challenge_id"], "agent": name,
                                               "answer": "ok", "evidence_refs": refs, "factors_considered": {}}),
            Output("debate.round.2.vote", {"round": 2, "agent": name, "vote": "KEEP",
                                           "chosen_property_id": challenge["subject_property_id"],
                                           "reason": "ok", "evidence_refs": refs}),
        ):
            key = output_idempotency_key(TASK_ID, name, output)
            evidence.add(TASK_ID, TRACE, key, output.event_type, {"task_id": TASK_ID, **output.payload})
            final = agent.handle(envelope(output.event_type, output.payload, key, clock.now), ctx) or final

    [result] = final
    payload = result.payload
    assert payload["outcome"] == "CONSENSUS" and payload["recommended_property_id"] == "property-2"
    assert availability.calls == []
    assert payload["decision_inputs"]["availability_checked"] is False
    assert sorted(payload["decision_inputs"]["available_property_ids"]) == sorted(
        item["property_id"] for item in pool_doc["properties"])
    assert "Availability could not be rechecked because valid stay dates are missing." in payload["limitations"]
    step = next(item for item in plans.get_by_trace(TRACE)["steps"] if item["step_id"] == 6)
    assert step["status"] == "SKIPPED"
