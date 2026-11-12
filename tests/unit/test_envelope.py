"""Envelope + payload validation (R-6.12, R-6.13, R-6.14, R-6.17). Includes the NEGATIVE tests the professor requires."""
from __future__ import annotations

import copy
import json

import pytest
from event_contracts import (
    EnvelopeError,
    get_registry,
    make_envelope,
    message_key,
    sample_envelope,
    validate_envelope,
)

REGISTRY = get_registry()
TOPIC = "booking.requested"


def valid() -> dict:
    return copy.deepcopy(sample_envelope("booking.requested"))


def code_of(raw, topic: str = TOPIC) -> str:
    with pytest.raises(EnvelopeError) as info:
        validate_envelope(raw, topic)
    return info.value.code


# ---------------------------------------------------------------- positive
@pytest.mark.parametrize("event_type", sorted(REGISTRY.payload_specs))
def test_sample_is_valid_for_every_registered_event_type(event_type):
    topic = REGISTRY.topic_for_event_type(event_type)
    assert topic is not None, f"{event_type} does not belong to any topic"
    assert validate_envelope(sample_envelope(event_type), topic)["event_type"] == event_type


def test_valid_envelope_accepts_json_bytes_and_str():
    env = valid()
    raw = json.dumps(env)
    assert validate_envelope(raw, TOPIC) == env
    assert validate_envelope(raw.encode(), TOPIC) == env


def test_optional_payload_field_may_be_null():
    env = valid()
    env["payload"]["guest_message"] = None
    validate_envelope(env, TOPIC)


# ------------------------------------------------------- negative (R-6.17)
def test_not_json():
    assert code_of(b"this is not json {{{") == "ENVELOPE_NOT_JSON"


def test_empty_message():
    assert code_of(None) == "ENVELOPE_NOT_JSON"
    assert code_of(b"") == "ENVELOPE_NOT_JSON"


def test_json_but_not_an_object():
    assert code_of(b"[1,2,3]") == "ENVELOPE_NOT_OBJECT"


def test_nan_constant_rejected():
    assert code_of(b'{"a": NaN}') == "ENVELOPE_NOT_JSON"


def test_missing_trace_id():
    env = valid(); del env["trace_id"]
    assert code_of(env) == "ENVELOPE_SCHEMA"


def test_extra_envelope_field_rejected():
    env = valid(); env["extra"] = 1
    assert code_of(env) == "ENVELOPE_SCHEMA"


def test_bad_trace_id_format():
    env = valid(); env["trace_id"] = "123"
    assert code_of(env) == "ENVELOPE_SCHEMA"


def test_timestamp_without_utc_marker():
    env = valid(); env["timestamp"] = "2026-11-16T18:30:12"
    assert code_of(env) == "ENVELOPE_SCHEMA"


def test_timestamp_matches_pattern_but_is_not_a_real_time():
    env = valid(); env["timestamp"] = "2026-13-45T18:30:12.000Z"
    assert code_of(env) == "ENVELOPE_TIMESTAMP"


def test_actor_id_too_short():
    env = valid(); env["actor_id"] = "ab"
    assert code_of(env) == "ENVELOPE_SCHEMA"


def test_unknown_entity_type():
    env = valid(); env["entity"]["entity_type"] = "banana"
    assert code_of(env) == "ENVELOPE_SCHEMA"


def test_event_type_belongs_to_another_topic():
    env = valid(); env["event_type"] = "booking.approved"
    assert code_of(env) == "ENVELOPE_TOPIC_MISMATCH"


def test_unknown_event_type_under_valid_topic():
    env = valid(); env["event_type"] = "booking.requested.extra"
    assert code_of(env) == "ENVELOPE_UNKNOWN_EVENT_TYPE"


def test_unknown_topic():
    assert code_of(valid(), "booking.unknown") == "ENVELOPE_UNKNOWN_TOPIC"


def test_payload_missing_required_field():
    env = valid(); del env["payload"]["property_id"]
    assert code_of(env) == "PAYLOAD_INVALID"


def test_payload_unknown_field():
    env = valid(); env["payload"]["surprise"] = True
    assert code_of(env) == "PAYLOAD_INVALID"


def test_payload_value_out_of_range():
    env = valid(); env["payload"]["guest_count"] = 0
    assert code_of(env) == "PAYLOAD_INVALID"


def test_payload_wrong_type():
    env = valid(); env["payload"]["guest_count"] = "two"
    assert code_of(env) == "PAYLOAD_INVALID"


def test_payload_impossible_calendar_date():
    env = valid(); env["payload"]["check_in"] = "2026-02-30"
    assert code_of(env) == "PAYLOAD_INVALID"


def test_check_out_must_be_after_check_in():
    env = valid(); env["payload"]["check_out"] = env["payload"]["check_in"]
    with pytest.raises(EnvelopeError) as info:
        validate_envelope(env, TOPIC)
    assert info.value.code == "PAYLOAD_RULE"
    assert "check_out must be after payload.check_in" in info.value.message


def test_enum_value_outside_allowed_set():
    env = sample_envelope("booking.rejected"); env["payload"]["reason_code"] = "BECAUSE"
    assert code_of(env, "booking.rejected") == "PAYLOAD_INVALID"


# ------------------------------------------------------------ DLQ envelopes
def test_dlq_envelope_valid_on_dlq_topic_only():
    payload = {
        "source_topic": TOPIC, "source_partition": 1, "source_offset": 482, "consumer_group": "booking-worker",
        "attempts": 3, "failure_class": "TRANSIENT_EXHAUSTED", "failure_reason": "db timeout", "original_message": "{}",
    }
    env = make_envelope(
        "booking.requested.dlq", "dead_letter", "booking.requested-1-482", payload,
        actor_id="svc-booking-worker", idempotency_key="dlq-booking.requested-1-482",
    )
    validate_envelope(env, "booking.requested.dlq")
    # Sent to the normal topic instead, it must still be rejected: "booking.requested.dlq" is not a registered event type.
    assert code_of(env, TOPIC) == "ENVELOPE_UNKNOWN_EVENT_TYPE"


def test_dlq_topic_for_unknown_source_rejected():
    env = make_envelope(
        "nothing.here.dlq", "dead_letter", "x-0-0",
        {"source_topic": "nothing.here", "source_partition": 0, "source_offset": 0, "consumer_group": "g",
         "attempts": 1, "failure_class": "PERMANENT", "failure_reason": "r", "original_message": ""},
        actor_id="svc-x", idempotency_key="dlq-nothing.here-0-0",
    )
    assert code_of(env, "nothing.here.dlq") == "ENVELOPE_UNKNOWN_TOPIC"


# ------------------------------------------------------------ message keys
def test_message_key_follows_topics_yaml():
    booking = sample_envelope("booking.requested", payload={**valid()["payload"], "property_id": "property-777"})
    assert message_key("booking.requested", booking) == "property-777"
    ai = sample_envelope("ai.requests.created")
    assert message_key("ai.requests", ai) == ai["trace_id"]
    msg = sample_envelope("message.sent")
    assert message_key("message.sent", msg) == msg["payload"]["thread_id"]
