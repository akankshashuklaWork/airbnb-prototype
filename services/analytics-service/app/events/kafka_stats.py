"""Reads consumer lag and dead-letter volume straight from the broker (REQ-ANL-06, REQ-KAF-09).

These two numbers must match Kafka itself, so they are read from Kafka, not rebuilt from the logs.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Protocol

from event_contracts import DLQ_SUFFIX


class KafkaStats(Protocol):
    def snapshot(self) -> dict[str, Any]: ...  # {"consumer_lag": [{group, topic, lag}], "dlq_count": int}


class ConfluentKafkaStats:
    def __init__(self, bootstrap: str, timeout: float = 5.0):
        self.bootstrap, self.timeout = bootstrap, timeout

    def snapshot(self) -> dict[str, Any]:
        from confluent_kafka import Consumer, TopicPartition
        from confluent_kafka.admin import AdminClient

        try:  # moved to the top-level package in newer confluent-kafka releases (requirements allow >= 2.5)
            from confluent_kafka import ConsumerGroupTopicPartitions
        except ImportError:
            from confluent_kafka.admin import ConsumerGroupTopicPartitions

        admin = AdminClient({"bootstrap.servers": self.bootstrap})
        probe = Consumer({"bootstrap.servers": self.bootstrap, "group.id": "analytics-platform-probe",
                          "enable.auto.commit": False})  # never commits, so it never shows up as a group with lag
        try:
            def end(topic: str, partition: int) -> int:
                return probe.get_watermark_offsets(TopicPartition(topic, partition), timeout=self.timeout)[1]

            groups = [g.group_id for g in admin.list_consumer_groups().result(self.timeout).valid]
            lag: dict[tuple[str, str], int] = defaultdict(int)
            for group in groups:  # the admin API takes one group per call
                future = admin.list_consumer_group_offsets([ConsumerGroupTopicPartitions(group)])[group]
                for tp in future.result(self.timeout).topic_partitions:
                    if tp.offset >= 0:  # no committed offset yet: nothing to measure
                        lag[(group, tp.topic)] += max(0, end(tp.topic, tp.partition) - tp.offset)
            topics = probe.list_topics(timeout=self.timeout).topics
            dlq = sum(
                end(t, p) - probe.get_watermark_offsets(TopicPartition(t, p), timeout=self.timeout)[0]
                for t, meta in topics.items() if t.endswith(DLQ_SUFFIX) for p in meta.partitions
            )
            return {"consumer_lag": [{"group": g, "topic": t, "lag": n} for (g, t), n in sorted(lag.items())],
                    "dlq_count": dlq}
        finally:
            probe.close()
