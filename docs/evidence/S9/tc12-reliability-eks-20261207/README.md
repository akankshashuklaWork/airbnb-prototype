# TC-12 async workflow, duplicate, malformed event and DLQ, on the AWS EKS deployment, 2026-12-07 (REQ-REL-03)

Command (repo root): `yes "" | bash scripts/demo/tc12-reliability.sh trace-e245f1c8-f63f-43a8-b140-9360701e8507`
(a booking already confirmed on the cluster). Full output: `run.txt`. The run printed `attempts=undefined` for steps
without an attempt count; the script now omits it.

| Check | Result |
|---|---|
| Async path for the booking | `booking-worker` PROCESSED `booking.requested`, then pending/approved handled by 3 consumers each; 1 reservation |
| Same `booking.requested` message re-sent (same key and idempotency key) | `DUPLICATE_SKIPPED`; still **1** reservation for the trace |
| Broken message sent to `booking.requested` | `REJECTED_ENVELOPE` / `ENVELOPE_NOT_JSON`; `booking.requested.dlq` end offset **36 -> 37** |
| `booking-worker` consumer group afterwards | LAG 0 on all 3 partitions |
| Step-log totals on the cluster (all runs so far) | ATTEMPT_FAILED 162, DLQ_TRANSIENT_EXHAUSTED 53, DLQ_PERMANENT 18, DUPLICATE_SKIPPED 194, REJECTED_ENVELOPE 26 |

Not triggered live in this run: a retry. The retry and outage behaviour is in the step-log totals above and in the laptop
reliability tests (`../reliability-service-outage-20261127T083017Z.txt`).
