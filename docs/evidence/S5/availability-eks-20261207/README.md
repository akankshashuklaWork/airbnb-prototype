# Availability conflicts on the AWS EKS deployment, 2026-12-07 (R-13.3, REQ-PROP-03/04)

Two checks on the deployed system on AWS EKS, in the isolated namespace `airbnb-bench` (see
`docs/evidence/S16/benchmark-eks-20261207/README.md`). Both ran from a pod in that namespace, next to the services.

## 1. The MySQL race suite against the deployed MySQL (`test_availability_mysql.txt`)

`cd services/property-service && python -m pytest tests/test_availability_mysql.py -v`, with the pod's settings
pointing at the namespace's MySQL 8.0 (StatefulSet on an EBS volume). The property API runs in-process; every request
has its own thread and MySQL connection. **7 passed**: 50 guests reserving the same nights (1 wins), 40 random
overlapping requests never hold a night twice, the same reservation retried at once holds once, two host tabs blocking
overlapping ranges (one wins, disjoint ranges both win), the `expected_version` race (first commit wins), release frees
the nights, version equals the number of events. Same tests and result as
`../us13-availability-mysql-rerun-20261128T192245Z.txt`.

## 2. Over HTTP to the deployed property-service (`live-http-race.json`, script `race_live.py`)

New for this run: the requests go over the network to the running `property-service` pod
(`POST /properties/availability`), not to an in-process app. The script creates a host and a listing through the real
APIs, then:

| Race | Result |
|---|---|
| 50 RESERVEs of the same three nights at once, as booking-service sends them | 1 x 200, 49 x 409 `DATES_UNAVAILABLE`, in 1.14 s; MySQL holds the three nights for the winner only |
| Two host BLOCKs of overlapping ranges at once, both sent with the `availability_version` read just before | 1 x 201, 1 x 409 `STALE_AVAILABILITY` |
| The same `reservation_id` sent 10 times at once | 10 x 200, one active block: idempotent |

`passed: true`. The first attempt of the script failed on race 2 with 422 `VALIDATION_ERROR` because it sent a `reason`
field the API does not take; the field was removed and the whole script run again on a new listing. The file is the
second run.

## Not covered here

The conflict through the full booking path (guest request, Kafka, booking worker, host approval, ledger) is in the
booking-service end-to-end tests (`scripts/test_reliability.sh`, unavailable-date conflict); they were not re-run on EKS
for this folder.
