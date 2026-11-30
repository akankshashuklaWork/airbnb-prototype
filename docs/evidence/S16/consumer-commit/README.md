# Consumer loop survives a failed offset commit

Found after the 100-user load tests on 2026-11-30: the matcher, value, risk and chair consumers stopped with about 1,750 messages unprocessed, their logs ending in `Commit failed: Not coordinator`. `ConsumerRunner.run` committed each offset with `commit(asynchronous=False)` and did not catch a failure, so a `NOT_COORDINATOR` or `REBALANCE_IN_PROGRESS` error while the consumer group moved under load ended the loop and the agent stopped processing until restarted.

Change (`shared/platform/src/platform_kit/consumer.py`): a commit that fails with a non-fatal Kafka error is logged as a warning, counted in `commit_failures`, and the loop continues. A fatal error still stops the loop. This is safe because the commit happens only after the message was handled and recorded in the idempotency store: if Kafka redelivers it, the processor skips it as a duplicate, and the next successful commit on the partition covers the offset.

Checked on 2026-11-30 (UTC):

- `unit-tests.txt`: the unit suite, including three new tests in `tests/unit/test_processor.py`: a non-fatal commit failure does not stop the loop and the next message is handled and committed; a message redelivered after a failed commit is handled once; a fatal commit failure still stops the loop. The previous code fails the first two, and a version that swallows fatal errors fails the third.
- The ai-service (648), analytics-service (112) and review-worker (8) suites, which use this consumer, pass.
- The full stack started from this branch ran a debate to `CONSENSUS` with every agent present; no commit failure occurred in normal use, so the new warning did not appear.
- `ruff.txt`: `ruff check .` passes.

Not reproduced here: the coordinator move itself, which needs the load test; the tests inject the same `KafkaException` that confluent-kafka raises.
