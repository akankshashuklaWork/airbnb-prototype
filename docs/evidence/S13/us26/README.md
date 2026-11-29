# US-26 verification

The matcher and value agents run as separate processes. Each uses its own `agent-matcher` or `agent-value` consumer group. Start the parser and the application services separately, then run each command in its own terminal from the repository root:

```sh
set -a
[ ! -f .env ] || . ./.env
set +a
PYTHONPATH=services/ai-service:shared/event-contracts/src:shared/platform/src:shared/api-contract/src .venv/bin/python -m app.agents.run_matcher
```

```sh
set -a
[ ! -f .env ] || . ./.env
set +a
PYTHONPATH=services/ai-service:shared/event-contracts/src:shared/platform/src:shared/api-contract/src .venv/bin/python -m app.agents.run_value
```

The targeted tests exercise both agents through the real harness output validator. The divergence test uses the checked-in US-37 dataset `us37-v1-274f1fca8c60f3d4`, with 200 generated properties and 50 generated requests. For each request, the test applies city and guest-capacity eligibility, uses the property-service rating-descending order, and caps the pool at 40 before comparing the agents' top choice. It measures ranking disagreement only; it does not evaluate ranking quality against human labels or exercise a live Kafka broker.

Raw suite output is recorded in `unit-tests.txt`; the benchmark measurement is recorded in `benchmark.txt`.

Re-run during review (`unit-tests-rerun-*.txt`): the whole `services/ai-service` suite with the local MongoDB reachable, 247 passed and none skipped; `unit-tests.txt` above was recorded on a machine without MongoDB, so some tests were skipped. Neither run starts the agents as real processes: the commands above remain unrun here.
