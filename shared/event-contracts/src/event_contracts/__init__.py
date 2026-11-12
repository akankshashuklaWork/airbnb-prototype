"""Shared Kafka event contracts: envelope, topic registry, payload schemas, validation."""
from .envelope import (
    EnvelopeError,
    make_envelope,
    message_key,
    new_trace_id,
    utc_now_iso,
    validate_envelope,
)
from .registry import DLQ_SUFFIX, Registry, TopicSpec, dlq_topic, get_registry, load_registry
from .samples import sample_envelope, sample_payload

__all__ = [
    "EnvelopeError", "validate_envelope", "make_envelope", "message_key", "new_trace_id", "utc_now_iso",
    "Registry", "TopicSpec", "get_registry", "load_registry", "dlq_topic", "DLQ_SUFFIX",
    "sample_payload", "sample_envelope",
]
