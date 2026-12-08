# Concurrent booking through the full path on the AWS EKS deployment, 2026-12-07 (R-13.3)

The earlier EKS check (`../availability-eks-20261207/`) raced property-service directly from inside the cluster. This one
goes through the **public website URL**, the same path a real user takes: user-service, booking-service API, Kafka,
booking worker, host approval, property-service ledger, MySQL.

## Run it

```bash
python3 docs/evidence/S5/concurrent-booking-eks-20261207/concurrent_booking_test.py 10
```

Python 3 standard library only; no repo setup, no AWS login. Each run creates a new test host, one listing in the city
"Racetest" (so it does not appear in demo searches) and N test guests. Exit code 0 = passed.

## What it does

1. N guests request the **same three nights** of one listing at the same moment.
2. The host **approves all N at the same moment**.
3. Reads the final statuses back.

## Result (`run-277a6a39.json`, N = 10)

| Step | Result |
|---|---|
| 10 concurrent requests | 10 x 202, all 10 became `PENDING` (3.51 s) |
| 10 concurrent approvals | **1 x 200**, 9 x 409 `DATES_UNAVAILABLE` (1.36 s) |
| Final statuses | 1 `CONFIRMED`, 9 `DECLINED` |
| Nights held (`mysql-check.txt`) | 3 nights, all owned by the one winner |

`passed: true`. No double booking: the `calendar_nights` primary key `(property_id, night)` admits one reservation per
night, whatever order the approvals arrive in.

## Not covered

Instant-book listings (first request wins at the worker, no host approval) were not raced in this run.
