# Demo scripts for the AWS EKS deployment

Run from the repo root. They need the AWS profile `airbnb-prototype`, `kubectl` access to the `airbnb-prototype` cluster
(`aws eks update-kubeconfig --region us-east-2 --name airbnb-prototype --alias airbnb-prototype`), and the trace id of a
booking (DevTools, response header `X-Trace-Id`). Each pauses between sections: press Enter to go on.

| Script | Shows | Writes anything? | Tested on EKS |
|---|---|---|---|
| `show-booking.sh <trace-id>` | One booking in Kafka (envelope, consumer lag), the MongoDB event and step logs, and MySQL (reservation, status history, nights held) | No, read only | Yes, 2026-12-07, on an existing confirmed booking |
| `tc12-reliability.sh <trace-id>` | Re-sends the same `booking.requested` message (duplicate) and a broken one (malformed), then shows the duplicate skipped, the DLQ count +1, one reservation, lag 0, and the retry/DLQ counts | Yes: one duplicate message (skipped by design) and one malformed message (goes to `booking.requested.dlq`) | **Not yet**: the read-only parts were checked, the two writes were not run |

The concurrent booking test is in `docs/evidence/S5/concurrent-booking-eks-20261207/`.
