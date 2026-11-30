from __future__ import annotations

from platform_kit import MessageProcessor, MySQLIdempotencyStore, ValidatingProducer

from ..config import Settings
from ..domain.ai_approvals import AiApprovalRecorder
from ..repository.reservations_mysql import MySQLReservationRepository

SERVICE = "booking-service"
GROUP = "booking-ai-approvals"
TOPICS = ["ai.results"]


def build_processor(
    settings: Settings,
    *,
    group: str = GROUP,
    repo: MySQLReservationRepository | None = None,
    producer: ValidatingProducer | None = None,
) -> MessageProcessor:
    repo = repo or MySQLReservationRepository(settings)
    producer = producer or ValidatingProducer(settings.kafka_bootstrap, SERVICE)
    return MessageProcessor(
        group_id=group,
        service_name=SERVICE,
        handler=AiApprovalRecorder(repo).handle,
        dedupe=MySQLIdempotencyStore(repo.connect),
        dlq_publisher=lambda topic, envelope: producer.publish(topic, envelope, flush=True),
        record_after_success=True,
    )
