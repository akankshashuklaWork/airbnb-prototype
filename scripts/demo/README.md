# Demo scripts for the AWS EKS deployment

Run from the repo root. The `.sh` scripts need the AWS profile `airbnb-prototype` and `kubectl` access to the cluster
(`aws eks update-kubeconfig --region us-east-2 --name airbnb-prototype --alias airbnb-prototype`). `show-booking.sh` and
`tc12-reliability.sh` take the trace id of a booking (DevTools, response header `X-Trace-Id`) and pause between sections:
press Enter to go on.

| Test case | Command | Writes anything? | Evidence of a run on EKS |
|---|---|---|---|
| TC-11 / one booking end to end | `bash scripts/demo/show-booking.sh <trace-id>` | No | tested 2026-12-07 |
| TC-12 duplicate, malformed, DLQ | `bash scripts/demo/tc12-reliability.sh <trace-id>` | One duplicate (skipped) and one malformed message (to the DLQ) | `docs/evidence/S9/tc12-reliability-eks-20261207/` |
| TC-14 concurrent booking | `python3 docs/evidence/S5/concurrent-booking-eks-20261207/concurrent_booking_test.py 10` | A test host, listing (city "Racetest") and 10 guests | `docs/evidence/S5/concurrent-booking-eks-20261207/` |
| TC-15 Redis cache | `bash scripts/demo/tc15-cache.sh` (add `--redis-down` to stop and restart Redis) | A demo listing, deleted at the end; `--redis-down` stops Redis for ~30 s | `docs/evidence/S6/tc15-cache-eks-20261207/` |

The TC-14 script needs only Python 3 (no AWS login). TC-15 without `--redis-down` needs only `curl` and Python 3.
