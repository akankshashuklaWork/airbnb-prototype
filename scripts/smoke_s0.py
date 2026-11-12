#!/usr/bin/env python
"""S0 smoke test = the first piece of EVIDENCE (docs/evidence/S0/).

Against the REAL broker it proves, in one run:
  1. a valid event is produced and consumed exactly once;
  2. a duplicate delivery of that event is skipped (idempotency);
  3. a transient handler failure is retried 3 times (0.5 s, 1 s waits) and then dead-lettered;
  4. a message that is not JSON, and one with an invalid payload, are rejected to <topic>.dlq with reason + trace_id;
  5. the producer refuses to publish an invalid envelope in the first place;
  6. offsets are committed manually, after handling.

Prerequisites:  make up && make topics        Run:  make smoke
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "shared/event-contracts/src"), str(ROOT / "shared/platform/src")]

from event_contracts import EnvelopeError, dlq_topic, make_envelope, validate_envelope  # noqa: E402
from platform_kit import (  # noqa: E402
    ConsumerRunner,
    InMemoryIdempotencyStore,
    MessageProcessor,
    StepLogger,
    TransientError,
    ValidatingProducer,
)

TOPIC = "booking.requested"


def booking_envelope(property_id: str, idempotency_key: str) -> dict[str, Any]:
    return make_envelope(
        TOPIC, "reservation", f"reservation-{uuid.uuid4()}",
        {
            "reservation_id": f"reservation-{uuid.uuid4()}", "property_id": property_id, "guest_id": "guest-smoke0001",
            "check_in": "2026-12-02", "check_out": "2026-12-04", "guest_count": 2,
        },
        actor_id="guest-smoke0001", idempotency_key=idempotency_key,
    )


def run_smoke(bootstrap: str) -> dict[str, Any]:
    from confluent_kafka import Consumer, Producer

    run_id = uuid.uuid4().hex[:8]
    group = f"s0-smoke-{run_id}"
    dlq = dlq_topic(TOPIC)
    step_records: list[dict[str, Any]] = []
    handled: list[str] = []

    producer = ValidatingProducer(bootstrap, "smoke-s0")

    # The DLQ watcher joins BEFORE anything is produced, so it sees only this run's dead letters.
    watcher = Consumer({"bootstrap.servers": bootstrap, "group.id": f"{group}-dlq", "auto.offset.reset": "latest",
                        "enable.auto.commit": False})
    assigned = {"ok": False}
    watcher.subscribe([dlq], on_assign=lambda c, p: assigned.update(ok=True))
    deadline = time.monotonic() + 30
    while not assigned["ok"]:
        if time.monotonic() > deadline:
            raise TimeoutError("DLQ watcher was not assigned partitions — are the topics created? run: make topics")
        watcher.poll(0.2)

    def handler(envelope: dict[str, Any], msg: Any) -> None:
        if envelope["payload"]["property_id"] == "property-fail-transient":
            raise TransientError("simulated database timeout")
        handled.append(envelope["idempotency_key"])

    processor = MessageProcessor(
        group_id=group, service_name="smoke-s0", handler=handler, dedupe=InMemoryIdempotencyStore(),
        dlq_publisher=lambda topic, env: producer.publish(topic, env, flush=True),
        step_logger=StepLogger("smoke-s0", sink=step_records.append),
    )
    runner = ConsumerRunner(bootstrap, group, [TOPIC], processor, auto_offset_reset="latest")
    runner.wait_for_assignment()

    # ---- produce ---------------------------------------------------------------------------------------------
    valid = booking_envelope("property-smoke-1", f"booking-request-{run_id}-1")
    transient = booking_envelope("property-fail-transient", f"booking-request-{run_id}-2")

    producer_rejection = None
    bad = json.loads(json.dumps(valid))
    bad["payload"]["check_out"] = bad["payload"]["check_in"]
    try:
        producer.publish(TOPIC, bad)
    except EnvelopeError as exc:
        producer_rejection = {"code": exc.code, "message": exc.message}

    producer.publish(TOPIC, valid, flush=True)
    producer.publish(TOPIC, valid, flush=True)       # duplicate delivery of the same event
    producer.publish(TOPIC, transient, flush=True)

    rogue = Producer({"bootstrap.servers": bootstrap})  # a producer that skips validation
    rogue.produce(TOPIC, b"this is not json {{{")
    missing_field = booking_envelope("property-smoke-2", f"booking-request-{run_id}-3")
    del missing_field["payload"]["property_id"]
    rogue.produce(TOPIC, json.dumps(missing_field).encode())
    rogue.flush(10)

    # ---- consume ---------------------------------------------------------------------------------------------
    started = time.monotonic()
    handled_count = runner.run(lambda: time.monotonic() - started > 60, max_messages=5)
    offsets = runner.committed_offsets()

    dead: list[dict[str, Any]] = []
    deadline = time.monotonic() + 20
    while len(dead) < 3 and time.monotonic() < deadline:
        msg = watcher.poll(0.5)
        if msg is not None and msg.error() is None:
            dead.append(validate_envelope(msg.value(), dlq))   # a DLQ record must itself be a valid envelope
    runner.close()
    watcher.close()

    reasons = sorted(d["payload"]["failure_reason"].split(":")[0] for d in dead)
    checks = {
        "messages_consumed_is_5": handled_count == 5,
        "valid_event_handled_exactly_once": handled == [valid["idempotency_key"]],
        "duplicate_skipped": processor.stats["DUPLICATE_SKIPPED"] == 1,
        "three_dead_letters_received": len(dead) == 3,
        "dead_letter_reasons_expected": any(r.startswith("ENVELOPE_NOT_JSON") for r in reasons)
        and any(r.startswith("PAYLOAD_INVALID") for r in reasons)
        and any("TransientError" in d["payload"]["failure_reason"] for d in dead),
        "transient_failure_used_3_attempts": any(
            d["payload"]["attempts"] == 3 and d["payload"]["failure_class"] == "TRANSIENT_EXHAUSTED" for d in dead
        ),
        "two_retries_counted": processor.stats["RETRY"] == 2,
        "producer_refused_invalid_envelope": producer_rejection is not None and producer_rejection["code"] == "PAYLOAD_RULE",
        "transient_dead_letter_kept_original_trace_id": any(
            d["trace_id"] == transient["trace_id"] for d in dead
        ),
    }
    return {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "bootstrap": bootstrap,
        "run_id": run_id,
        "consumer_group": group,
        "checks": checks,
        "all_passed": all(checks.values()),
        "processor_stats": dict(processor.stats),
        "producer_side_rejection": producer_rejection,
        "committed_offsets_after_run": offsets,
        "dead_letter_records": dead,
        "step_log": step_records,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--bootstrap", default=os.environ.get("KAFKA_BOOTSTRAP", "localhost:9092"))
    parser.add_argument("--no-save", action="store_true", help="do not write the evidence JSON file")
    args = parser.parse_args()

    result = run_smoke(args.bootstrap)
    print("\nS0 smoke test")
    for name, ok in result["checks"].items():
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
    print("  processor stats:", result["processor_stats"])
    print("  dead letters:", [(d["payload"]["failure_class"], d["payload"]["attempts"], d["payload"]["failure_reason"][:60])
                              for d in result["dead_letter_records"]])

    if not args.no_save:
        out_dir = ROOT / "docs/evidence/S0"
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"smoke-{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}.json"
        path.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
        print(f"  evidence saved: {path.relative_to(ROOT)}")
    print("RESULT:", "ALL CHECKS PASSED" if result["all_passed"] else "SOME CHECKS FAILED")
    return 0 if result["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
