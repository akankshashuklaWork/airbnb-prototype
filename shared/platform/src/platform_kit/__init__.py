"""Shared platform kit: validating producer, resilient consumer, retry, DLQ, idempotency, step log."""
from .consumer import ConsumerRunner
from .dlq import build_dlq_envelope, extract_trace_id
from .errors import PermanentError, PublishError, TransientError
from .idempotency import IdempotencyStore, InMemoryIdempotencyStore
from .outbox import MySQLIdempotencyStore, OutboxRelay, mark_processed
from .processor import MessageProcessor, Outcome
from .producer import ValidatingProducer
from .retry import compute_backoff
from .steplog import StepLogger

__all__ = [
    "ConsumerRunner", "MessageProcessor", "Outcome", "ValidatingProducer", "StepLogger",
    "TransientError", "PermanentError", "PublishError",
    "IdempotencyStore", "InMemoryIdempotencyStore", "build_dlq_envelope", "extract_trace_id", "compute_backoff",
    "OutboxRelay", "MySQLIdempotencyStore", "mark_processed",
]
