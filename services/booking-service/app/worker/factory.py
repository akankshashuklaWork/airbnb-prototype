"""Wires the booking-worker together. One place, so the runner process and the end-to-end tests build it the same way.

    booking.requested -> validate envelope -> already done? -> BookingWorker.handle (up to 3 tries) -> DLQ if it cannot
    handle = one MySQL transaction: reservation, history row, outbox row, processed_events marker

`record_after_success=False`: the worker writes its own `processed_events` marker INSIDE its transaction (ADR-004), so
the shared processor only has to ask "is it done?" first.
"""

from __future__ import annotations

from platform_kit import MessageProcessor, MySQLIdempotencyStore, ValidatingProducer

from ..clients.property_client import HttpPropertyDirectory
from ..clients.service_token import make_service_token
from ..config import Settings
from ..domain.worker import BookingWorker, PropertyDirectory
from ..repository.reservations_mysql import MySQLReservationRepository

SERVICE = "booking-worker"
TOPIC = "booking.requested"


def build_processor(
    settings: Settings,
    *,
    group: str | None = None,
    repo: MySQLReservationRepository | None = None,
    directory: PropertyDirectory | None = None,
    producer: ValidatingProducer | None = None,
    **processor_options,
) -> MessageProcessor:
    group = group or settings.worker_group
    repo = repo or MySQLReservationRepository(settings)
    directory = directory or HttpPropertyDirectory(
        settings.property_service_url, service_token=lambda: make_service_token(settings.jwt_secret)
    )
    producer = producer or ValidatingProducer(settings.kafka_bootstrap, SERVICE)
    # the SAME group name in both places, or "is it done?" looks elsewhere; an instant-book listing needs RESERVE as well
    ledger = directory if hasattr(directory, "reserve") else None
    worker = BookingWorker(repo, directory, group, ledger)
    return MessageProcessor(
        group_id=group,
        service_name=SERVICE,
        handler=worker.handle,
        dedupe=MySQLIdempotencyStore(repo.connect),
        dlq_publisher=lambda topic, envelope: producer.publish(topic, envelope, flush=True),  # raises if undelivered
        record_after_success=False,
        **processor_options,
    )
