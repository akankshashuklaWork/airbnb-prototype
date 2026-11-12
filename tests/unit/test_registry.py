"""Topic registry and payload DSL (docs/kafka-event-contracts.md §2–§3)."""
from __future__ import annotations

import pytest
from event_contracts import dlq_topic, get_registry
from event_contracts.registry import parse_field

REG = get_registry()


def test_topic_registry_has_the_21_designed_topics():
    assert len(REG.topics) == 21
    for required in ("booking.requested", "ai.requests", "debate.round.0", "debate.round.1", "debate.round.2", "ai.results"):
        assert required in REG.topics


def test_all_topics_have_three_partitions_and_a_key_rule():
    for spec in REG.topics.values():
        assert spec.partitions == 3
        assert spec.key == "trace_id" or spec.key.startswith("payload.")
    assert REG.dlq_partitions == 1


def test_ai_topics_are_keyed_by_trace_id():  # ADR-005
    for topic in ("ai.requests", "debate.round.0", "debate.round.1", "debate.round.2", "ai.results"):
        assert REG.topics[topic].key == "trace_id"


def test_booking_topics_are_keyed_by_property_id():  # ADR-003 layer 2
    for topic in REG.topics:
        if topic.startswith("booking."):
            assert REG.topics[topic].key == "payload.property_id"


def test_every_event_type_maps_to_exactly_one_topic_by_longest_prefix():
    assert REG.topic_for_event_type("debate.round.2.vote") == "debate.round.2"
    assert REG.topic_for_event_type("ai.requests.parsed") == "ai.requests"
    assert REG.topic_for_event_type("nothing.at.all") is None


def test_dlq_topic_name():
    assert dlq_topic("booking.requested") == "booking.requested.dlq"


@pytest.mark.parametrize(
    "spec,required",
    [("str", True), ("str?", False), ("int[1..16]", True), ("num[..1]", True), ("enum[A|B]", True), ("arr[str]?", False)],
)
def test_parse_field_required_flag(spec, required):
    assert parse_field(spec)[1] is required


def test_parse_field_ranges_and_enum():
    schema, _, _ = parse_field("int[1..16]")
    assert schema == {"type": "integer", "minimum": 1, "maximum": 16}
    schema, _, _ = parse_field("num[0..]")
    assert schema == {"type": "number", "minimum": 0.0}
    schema, _, _ = parse_field("enum[KEEP|SWITCH|ABSTAIN]")
    assert schema == {"enum": ["KEEP", "SWITCH", "ABSTAIN"]}
    assert parse_field("date")[2] is True


def test_optional_fields_accept_null():
    schema, _, _ = parse_field("str?")
    assert {"type": "null"} in schema["anyOf"]


def test_unknown_spec_is_an_error():
    with pytest.raises(ValueError):
        parse_field("banana")
