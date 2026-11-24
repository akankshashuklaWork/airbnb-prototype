"""A new consumer group on 'latest' starts at the end as decided when partitions are assigned, not later on its first fetch.

Without this, messages produced right after wait_for_assignment() could be skipped (seen as a flaky CI run of the S0
smoke test, reproduced locally with a real broker). Here a fake consumer checks the decision itself, with no broker.
"""
from __future__ import annotations

import pytest

pytest.importorskip("confluent_kafka")

from confluent_kafka import OFFSET_INVALID, TopicPartition  # noqa: E402
from platform_kit import ConsumerRunner  # noqa: E402


class FakeConsumer:
    def __init__(self, committed: dict[int, int], end: dict[int, int]):
        self._committed, self._end, self.assigned = committed, end, None

    def subscribe(self, topics, on_assign=None):
        self.on_assign = on_assign

    def committed(self, partitions, timeout=None):
        return [TopicPartition(p.topic, p.partition, self._committed.get(p.partition, OFFSET_INVALID)) for p in partitions]

    def get_watermark_offsets(self, tp, timeout=None):
        return (0, self._end[tp.partition])

    def assign(self, partitions):
        self.assigned = {p.partition: p.offset for p in partitions}


def assign(reset, committed, end):
    fake = FakeConsumer(committed, end)
    runner = ConsumerRunner("x", "g", ["t"], processor=None, auto_offset_reset=reset, consumer=fake)
    fake.on_assign(fake, [TopicPartition("t", p) for p in end])
    return runner, fake


def test_a_new_group_on_latest_is_pinned_to_the_end_of_every_partition_at_assignment():
    runner, fake = assign("latest", {}, {0: 10, 1: 0, 2: 7})
    assert fake.assigned == {0: 10, 1: 0, 2: 7} and runner._assigned is True


def test_a_group_that_already_committed_keeps_its_place_and_only_new_partitions_are_pinned():
    _, fake = assign("latest", {0: 4}, {0: 10, 1: 5})
    assert fake.assigned == {0: OFFSET_INVALID, 1: 5}  # "invalid" = carry on from the group's committed offset


def test_earliest_is_left_alone():
    runner, fake = assign("earliest", {}, {0: 10})
    assert fake.assigned is None and runner._assigned is True
