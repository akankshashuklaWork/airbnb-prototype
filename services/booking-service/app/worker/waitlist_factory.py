from __future__ import annotations

from typing import Any

from platform_kit import MessageProcessor, MySQLIdempotencyStore, ValidatingProducer

from ..clients.property_client import HttpPropertyDirectory
from ..clients.service_token import make_service_token
from ..config import Settings
from ..domain.waitlist_worker import WaitlistWorker
from ..repository.waitlist import MySQLWaitlistRepository

SERVICE = "booking-service"
GROUP = "waitlist-worker"
TOPICS = ["booking.cancelled", "availability.updated", "waitlist.expired"]


def build_processor(
    settings: Settings,
    *,
    group: str = GROUP,
    repository: MySQLWaitlistRepository | None = None,
    directory: HttpPropertyDirectory | None = None,
    producer: Any = None,
) -> tuple[MessageProcessor, WaitlistWorker, MySQLWaitlistRepository]:
    repository = repository or MySQLWaitlistRepository(settings)
    producer = producer or ValidatingProducer(settings.kafka_bootstrap, SERVICE)
    directory = directory or HttpPropertyDirectory(
        settings.property_service_url,
        service_token=lambda: make_service_token(settings.jwt_secret),
    )
    worker = WaitlistWorker(repository, directory)
    processor = MessageProcessor(
        group_id=group,
        service_name=SERVICE,
        handler=worker.handle,
        dedupe=MySQLIdempotencyStore(repository.connect),
        dlq_publisher=lambda topic, envelope: producer.publish(topic, envelope, flush=True),
        record_after_success=True,
    )
    return processor, worker, repository
