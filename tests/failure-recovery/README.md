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

## AI agent timeout and invalid output (core challenge #5, REQ-AI-17, REQ-AI-18, US-39)

Fault injection is off by default. With `AI_FAULT_INJECTION=1` on ai-service and the agents, a request may carry
`inject_fault`: `invalid:<agent>` breaks that agent's output (its `task_id` is replaced, so the harness check rejects it)
and `delay:<agent>:<seconds>` holds that agent's output for the given time before the harness checks its deadline.

| Behaviour | Where it is decided | Test |
|---|---|---|
| Invalid output is rejected, logged as `INVALID_OUTPUT` and never published | `AgentRunner._emit` with `check_output` | `services/ai-service/tests/test_fault_injection_debates.py::test_invalid_matcher_output_is_rejected_logged_and_never_stored` |
| An output later than the agent deadline (15 s for matcher, value and risk, 10 s for the auditor) is dropped as `LATE_DROPPED` | `AgentRunner._emit` | `...::test_delayed_risk_output_is_dropped_as_late_after_its_deadline` |
| The chair waits for its round deadline (15 s round 0, 10 s round 2), continues with at least 2 of 3 opinions and names the missing agent | `ChairAgent` deadlines and the chair sweeper | `...::test_chair_continues_without_the_invalid_matcher_and_marks_the_result_partial`, `...::test_invalid_auditor_vote_waits_for_the_round_two_deadline_and_is_partial` |
| A missing risk agent still gives a recommendation, marked `PARTIAL`, with the limitation that safety was not assessed | `chair_decision._apply_rule_without_safety` | `...::test_chair_finishes_the_delayed_debate_within_sixty_seconds_as_partial`, `services/ai-service/tests/test_chair_decision.py::test_missing_risk_agent_recommends_without_assuming_safety` |
| Partial results stay isolated and replay exactly | `domain/debate_audit.py` | `...::test_partial_results_stay_isolated_and_replay_exactly` |
| Latency and quality effect against a baseline | `harness/fault_check.py` | `...::test_quality_and_latency_effect_against_the_baseline`, `services/ai-service/tests/test_fault_check.py` |

The in-process tests run the real matcher, value, risk, auditor and chair with the production deadlines; a delay moves a
test clock instead of sleeping, so they take about a second.

Real-stack repro (needs `make up`, `make topics`, and the services started with fault injection on):

```bash
AI_FAULT_INJECTION=1 scripts/run_services.sh up
cd services/ai-service
PYTHONPATH=.:../../shared/event-contracts/src:../../shared/platform/src:../../shared/api-contract/src \
  ../../.venv/bin/python -m app.harness.fault_check --output ../../docs/evidence/S16/us39/fault-check.json
```

It runs a baseline request, then `invalid:matcher`, then `delay:risk:30`, and for each one checks the state, the latency
(at most 60 s), the missing agent, the `PARTIAL` outcome, the limitation text, the harness log line and that the faulty
opinion was never stored, and compares latency, recommendation and confidence with the baseline.
