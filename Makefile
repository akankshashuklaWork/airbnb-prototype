# Convenience commands. Everything here is a thin wrapper — read the recipe to see exactly what runs.
PY := .venv/bin/python

.PHONY: venv up down wipe topics topics-check mongo-init mongo-migrate test test-services test-reliability lint smoke logs ps services-up services-down services-status services-logs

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

mongo-migrate:       ## US-04: swap the old messaging thread index for the new one. Run ONCE on a database created before it (safe to repeat)
	cd services/messaging-service && PYTHONPATH="$(CURDIR)/shared/event-contracts/src:$(CURDIR)/shared/platform/src:$(CURDIR)/shared/api-contract/src" "$(CURDIR)/$(PY)" -m app.migrate

test:                ## unit tests (no Docker needed)
	$(PY) -m pytest tests/unit -q

test-services:       ## every service's tests (database tests skip themselves unless their database is reachable)
	PATH="$(CURDIR)/.venv/bin:$$PATH" sh scripts/run_service_tests.sh

lint:
	$(PY) -m ruff check .

test-reliability:    ## the five reliability tests (REQ-REL-03): outage, restart, duplicate, malformed, date conflict -> docs/evidence/S9/
	PY="$(PY)" sh scripts/test_reliability.sh

services-up:         ## start APIs, workers, realtime gateway and the AI debate workers in the background (needs make up + make topics)
	PY="$(PY)" scripts/run_services.sh up

seed-demo:           ## realistic demo data through the running services (hosts, guests, 32 listings, reviews, pending requests); CREDS=path outside the repo
	$(PY) scripts/seed_demo_data.py --creds "$(or $(CREDS),$(HOME)/airbnb-prototype-demo-creds.json)" $(SEED_ARGS)

services-down:       ## stop them gracefully
	scripts/run_services.sh down

services-status:     ## which are running
	scripts/run_services.sh status

services-logs:       ## follow all their logs (Ctrl+C leaves them running)
	scripts/run_services.sh logs

smoke:               ## S0 evidence: produce -> consume -> duplicate -> retry -> DLQ against the real broker
	$(PY) scripts/smoke_s0.py

logs:
	docker compose logs -f --tail=100

ps:
	docker compose ps
