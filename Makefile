# Convenience commands. Everything here is a thin wrapper — read the recipe to see exactly what runs.
PY := .venv/bin/python

.PHONY: venv up down wipe topics topics-check mongo-init test test-services test-reliability lint smoke logs ps

venv:                ## create .venv (Python 3.12) and install dev dependencies; uses uv when installed, else plain venv
	@if command -v uv >/dev/null 2>&1; then \
	  uv venv --python 3.12 .venv && uv pip install --python $(PY) -r requirements-dev.txt; \
	else \
	  echo "uv not found: using python3.12 -m venv"; \
	  python3.12 -m venv .venv && $(PY) -m pip install -r requirements-dev.txt; \
	fi

up:                  ## start MySQL, MongoDB, Redis, Kafka and wait until healthy
	docker compose up -d --wait

down:                ## stop containers (data kept in volumes)
	docker compose down

wipe:                ## DESTRUCTIVE: stop containers AND delete all data volumes
	docker compose down -v

topics:              ## create all Kafka topics (+ DLQs) from shared/event-contracts/topics.yaml
	$(PY) scripts/create_topics.py

topics-check:        ## compare the broker's topics with topics.yaml
	$(PY) scripts/create_topics.py --check

mongo-init:          ## re-apply MongoDB collections/indexes (idempotent)
	docker exec rental-mongo mongosh --quiet --file /docker-entrypoint-initdb.d/001_init.js

test:                ## unit tests (no Docker needed)
	$(PY) -m pytest tests/unit -q

test-services:       ## every service's tests (database tests skip themselves unless their database is reachable)
	PATH="$(CURDIR)/.venv/bin:$$PATH" sh scripts/run_service_tests.sh

lint:
	$(PY) -m ruff check .

test-reliability:    ## the five reliability tests (REQ-REL-03): outage, restart, duplicate, malformed, date conflict -> docs/evidence/S9/
	PY="$(PY)" sh scripts/test_reliability.sh

smoke:               ## S0 evidence: produce -> consume -> duplicate -> retry -> DLQ against the real broker
	$(PY) scripts/smoke_s0.py

logs:
	docker compose logs -f --tail=100

ps:
	docker compose ps
