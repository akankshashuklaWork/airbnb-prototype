# Failure recovery, re-measured (PERF-06, R-9.6), 2026-12-06

The brief asks for four numbers: retry duration, duplicate prevention, dead-letter count and final consistency after a
consumer restart. The earlier S9 evidence (2026-11-27) proved the behaviour; this run measures the four numbers again on
`main` at 50eb86c, for the performance report.

## How it was run

Real Kafka (KRaft, one broker), real MySQL 8, a real property-service process and a real booking-worker process that the
test kills with SIGKILL. Nothing is mocked. The tests are the five reliability tests from `make test-reliability`
(`scripts/test_reliability.sh`, unchanged), then the kill-and-restart test two more times.

The development booking-worker was stopped while the tests ran (the tests publish to the same `booking.requested` topic, and a
second consumer group would also have handled their events), and started again afterwards.

## Results

| Measure | Result | Where |
|---|---|---|
| **Retry duration** (property-service down) | Attempt 1 at 21:37:02.855, attempt 2 at 21:37:03.267, attempt 3 at 21:37:04.391; dead-lettered at 21:37:04.393. **1.54 s** from first attempt to the dead letter (the log reports 1552 ms for the message). 3 attempts, waits of about 0.4 s and 1.1 s | `reliability-service-outage-*.txt` |
| **Replay after the outage** | The same request, replayed once the service was back, was processed on the first attempt (82 ms) | same file |
| **Duplicate prevention** | The same Kafka message delivered twice: 1 reservation, the second delivery logged `DUPLICATE_SKIPPED` (8 ms) | `reliability-duplicate-event-*.txt` |
| **Duplicates after a crash after the database write** | The restarted worker recognised the row already saved, logged `DUPLICATE_SKIPPED` once and only committed the offset; 12 requests gave 12 reservations | `reliability-consumer-restart-*.txt` (third test in the file) |
| **Dead-letter count, malformed input** | 2 malformed messages were dead-lettered with their reason (`ENVELOPE_NOT_JSON`, `PAYLOAD_INVALID`), the valid message after them was saved, lag 0 | `reliability-malformed-event-*.txt` |
| **Dead-letter count, kill and restart** | 0 in all three runs | restart files |
| **Final consistency after a SIGKILL** | 120 requests in Kafka, the worker killed part-way: 120 reservations, 120 history rows, 120 outbox rows, 120 `processed_events` rows, consumer lag 0, in all three runs | restart files |
| **Recovery time after a hard kill** | 17.1 s, 17.1 s, 16.5 s from the kill to the last request done (session timeout set to 10 s, `BOOKING_SESSION_TIMEOUT_MS`) | restart files |
| **Split of the work** | Before the kill 27, 25 and 25 requests were saved; the restarted worker saved the other 93, 95 and 95. Duplicate skips in the restarted worker: 0 | restart files |
| **Unavailable-date conflict** | Both tests passed: a request for a night the host blocked meanwhile is declined by the real ledger; a cancel makes the dates bookable again | `reliability-unavailable-date-conflict-*.txt` |

All five reliability tests passed (1, 3, 1, 1 and 2 tests); the two extra runs of the kill test passed.

## What this does not show

- Three runs on one laptop, one broker. The recovery time is mostly the consumer group's session timeout; with Kafka's
  45 s default the 2026-11-27 measurement was 52 s. The 17 s here is the configured 10 s plus the rebalance and the
  work that was left.
- The crash is a SIGKILL of a process and a test harness that exits at a chosen point, not a power cut or a broker
  failure.
- The retry count and waits are the platform defaults; no other values were tried.
- Nobody besides the author has re-run these (R-13.15).

## Files

`reliability-service-outage-20261206T213700Z.txt`, `reliability-duplicate-event-20261206T213700Z.txt`,
`reliability-malformed-event-20261206T213700Z.txt`, `reliability-unavailable-date-conflict-20261206T213700Z.txt`,
`reliability-consumer-restart-20261206T213700Z.txt`, `reliability-consumer-restart-run2-20261206T213829Z.txt`,
`reliability-consumer-restart-run3-20261206T213851Z.txt`. Each is the unedited pytest output.
