# Failure and recovery tests (core challenge #2, REQ-BOOK-06, REQ-REL-03)

These tests live next to the service they exercise, in `services/booking-service/tests/`, because they start the real
booking-worker as an OS process and need that service's code. This folder is the map from the requirement to the tests.

Needs the stack: `make up && make topics`. One command runs all five reliability tests and saves one evidence file each in
`docs/evidence/S9/`:

```bash
make test-reliability
```

| Reliability test (REQ-REL-03) | Test | What it proves |
|---|---|---|
| Service outage | `test_e2e.py::test_property_service_outage_retries_then_dead_letters_and_a_replay_succeeds` | property-service stopped: 3 attempts, then `booking.requested.dlq`, nothing saved; after restart the replay succeeds |
| Consumer restart | `test_recovery.py::test_killing_the_worker_mid_stream...` and `...test_a_crash_before_or_after_the_database_write...` | kill -9 mid-stream, and a death before / after the database write: every request ends up processed exactly once, offsets reach the end |
| Duplicate event | `test_e2e.py::test_the_same_kafka_message_delivered_twice_makes_one_reservation` | the same message delivered twice makes one reservation |
| Malformed event | `test_recovery.py::test_malformed_events_go_to_the_dead_letter_topic...` | poison messages are dead-lettered with their position and never block the next valid message |
| Unavailable-date conflict | `test_approve_e2e.py::test_when_the_host_blocked_a_night_meanwhile...` and `test_instant_book_e2e.py::test_a_host_block...` | taken nights are refused by the real calendar |

Also in `test_recovery.py`: SIGTERM (a clean stop), an instant-book worker dying after it holds the nights but before it saves
(REQ-BOOK-06), and rebuilding a reservation from its status history (REQ-BOOK-12).

## Failure before versus after the database write (R-13.2)
The worker commits a Kafka offset only AFTER the message is handled, and writes the reservation, its history, its outbox row and
its `processed_events` marker in ONE transaction.
- **Dies before the write:** nothing is saved and the offset is not committed. Kafka redelivers the message and it is handled for
  the first time.
- **Dies after the write, before the offset commit:** the row and its marker exist, the offset is not committed. Kafka redelivers
  the message, the worker finds it in `processed_events`, skips it and commits the offset. No duplicate.

`crash_worker.py` is the test harness: the real worker process with a one-line fault injected at a chosen message. It is never
imported by the service.

## Recovery time after a hard crash
A crashed worker keeps its partitions until its Kafka session times out, so the replacement waits that long. Kafka's default is
45 s; the booking-worker sets 10 s (`BOOKING_SESSION_TIMEOUT_MS`). A clean stop (SIGTERM) leaves the group at once.
