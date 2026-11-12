#!/usr/bin/env python
"""Create every Kafka topic (and its .dlq) from shared/event-contracts/topics.yaml. Idempotent.

    python scripts/create_topics.py            # create missing topics
    python scripts/create_topics.py --check    # exit 1 if broker topics differ from topics.yaml
Topic auto-creation is disabled on the broker (ADR-002), so a typo in a topic name fails instead of silently creating one.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "shared/event-contracts/src"), str(ROOT / "shared/platform/src")]

from confluent_kafka import KafkaError, KafkaException  # noqa: E402
from confluent_kafka.admin import AdminClient, NewTopic  # noqa: E402
from event_contracts import dlq_topic, get_registry  # noqa: E402


def expected_topics() -> dict[str, tuple[int, int, dict[str, str]]]:
    reg = get_registry()
    replication = int(reg.defaults.get("replication_factor", 1))
    retention = str(reg.defaults.get("retention_ms", 604_800_000))
    wanted: dict[str, tuple[int, int, dict[str, str]]] = {}
    for name, spec in reg.topics.items():
        wanted[name] = (spec.partitions, replication, {"retention.ms": retention})
        wanted[dlq_topic(name)] = (reg.dlq_partitions, replication, {"retention.ms": retention})
    return wanted


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--bootstrap", default=os.environ.get("KAFKA_BOOTSTRAP", "localhost:9092"))
    parser.add_argument("--check", action="store_true", help="only compare, do not create")
    args = parser.parse_args()

    admin = AdminClient({"bootstrap.servers": args.bootstrap})
    wanted = expected_topics()
    existing = {n: len(t.partitions) for n, t in admin.list_topics(timeout=15).topics.items() if not n.startswith("__")}

    missing = sorted(set(wanted) - set(existing))
    extra = sorted(set(existing) - set(wanted))
    wrong = sorted(n for n in set(wanted) & set(existing) if existing[n] != wanted[n][0])

    if args.check:
        print(f"expected {len(wanted)} topics; broker has {len(existing)}")
        for label, names in (("MISSING", missing), ("EXTRA", extra), ("WRONG PARTITION COUNT", wrong)):
            for n in names:
                print(f"  {label}: {n}")
        return 0 if not (missing or wrong) else 1

    if missing:
        futures = admin.create_topics(
            [NewTopic(n, num_partitions=wanted[n][0], replication_factor=wanted[n][1], config=wanted[n][2]) for n in missing]
        )
        for name, future in futures.items():
            try:
                future.result()
                print(f"created  {name}  (partitions={wanted[name][0]})")
            except KafkaException as exc:
                if exc.args[0].code() == KafkaError.TOPIC_ALREADY_EXISTS:
                    print(f"exists   {name}")
                else:
                    print(f"FAILED   {name}: {exc}")
                    return 1
    print(f"done: {len(wanted)} topics expected, {len(wanted) - len(missing)} already existed, {len(missing)} created")
    if wrong:
        print("WARNING: partition count differs from topics.yaml for:", ", ".join(wrong))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
