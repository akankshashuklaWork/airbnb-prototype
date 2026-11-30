# Human approval guard for AI bookings: the missing consumer

`booking_db.ai_approvals` is the booking worker's guard for a booking made from an AI recommendation (R-7.36): with no approved row for the task and property, the booking is rejected with `INVALID_AI_APPROVAL`. `docs/database-design.md` and `docs/kafka-event-contracts.md` name its writer, the `booking-ai-approvals` consumer of `ai.results`, but it was never built, so every booking that carried `ai_task_id` was rejected, approved or not. The web app does not send `ai_task_id`, which is why the demo journey did not show it.

Change: `app/domain/ai_approvals.py` records each `ai.results.approval` (other `ai.results` events are ignored) through `save_ai_approval` in the MySQL and in-memory repositories. The latest decision for a task wins, by the event's timestamp, so an older message delivered late cannot undo a newer decision; a REJECTED decision removes the approval. `app/worker/ai_approvals_factory.py` and `ai_approvals_run.py` run it as consumer group `booking-ai-approvals` with the shared processor (envelope validation, idempotency, dead-letter topic), and `scripts/run_services.sh` starts it. It reads `ai.results` from the earliest offset, so approvals made before it started are recorded too.

Checked on 2026-11-30 (UTC), full local stack started from this branch:

- Before: reservation `reservation-60b866e2-f6f0-5648-af50-2e32e62e4fa8` (task `task-604e2642-0b5f-45f8-ae47-760118ea48cb`, approved by the guest) was REJECTED with reason `INVALID_AI_APPROVAL`, and `ai_approvals` was empty.
- After: the guest approved task `task-12c08904-88f1-4033-b252-f16038be0985`, booked the recommended property with `ai_task_id`, the worker moved it to PENDING in 0.3 s, the host approved it to CONFIRMED (`reservation-71cbc8c3-ab55-54cb-9191-4f11d58e59c6`), and `ai_approvals` holds the APPROVED_AS_IS row. An overlapping booking by another guest was then REJECTED.
- On start the consumer read the existing `ai.results` history (1,236 messages processed) and recorded the earlier approval of `task-92cd1abb-aff6-4155-8648-35e155f569fa`.
- `booking-tests.txt`: the booking-service suite against a real MySQL, including `tests/test_ai_approvals.py` (7 tests: the event matches the contract, an approval lets the booking through, no approval still rejects, EDITED counts and REJECTED does not, the latest decision wins, other events ignored, an unknown decision is permanent, and the same on a real MySQL). Two deliberate breaks each made a test fail: overwriting the decision regardless of time, and recording every `ai.results` event.
- `ruff.txt`: `ruff check .` passes.

Limitation: the guard still fails closed if a booking arrives before its approval event is recorded (the approval is consumed in well under a second, and in the run above the booking came after it); such a booking is rejected and can be requested again.
