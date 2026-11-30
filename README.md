# Airbnb Prototype

*A distributed rental and booking platform: SJSU Distributed Systems course project.*

> **Disclaimer:** this is an educational prototype in the style of a vacation-rental marketplace. It is not affiliated
> with, endorsed by, or sponsored by Airbnb, Inc. It uses no Airbnb logo, brand assets, photos, code or copy.

A three-tier, event-driven rental marketplace: a React client, REST microservices, Apache Kafka, MySQL, MongoDB and
Redis, plus a multi-agent AI assistant whose agents debate a recommendation before the guest approves it.
**Demo: Mon 2026-11-30.**

> **Status (2026-11-30):** the full stack runs locally. Guests and hosts can sign up, list, search, book, message and
> review; bookings go through Kafka with no double booking; search is cached in Redis; the AI assistant runs seven
> agents and asks the guest to approve, edit or reject. What is done **and verified** is tracked in
> `docs/project-progress.md`, with test output saved under `docs/evidence/`. Who built what: `docs/contributions.md`.

## Documents (start here)

| Read | For |
|---|---|
| `docs/onboarding.md` | How to join, work and resume; the rules everyone follows |
| `docs/project-progress.md` | What is done, with evidence, slice by slice |
| `docs/contributions.md` | Owner and pull requests for every slice |
| `docs/architecture.md` (+ `architecture-decisions.md`) | How the system works |
| `docs/kafka-event-contracts.md`, `docs/api-specification.md`, `docs/database-design.md` | The contracts everyone codes against |
| `docs/requirements.md`, `docs/user-stories.md`, `docs/ui-spec.md` | Requirements, stories and owners, UI direction |
| `docs/performance-report.md`, `tests/performance/README.md` | Load tests, cache and index results |
| `docs/extensions-proposal.md` | The proposed original extensions |

## Quick start (macOS, Docker Desktop with at least 16 GB memory)

```bash
cp .env.example .env            # local dev placeholders only (do not overwrite an existing .env)
make venv                       # Python 3.12 virtualenv and dev dependencies
make up                         # MySQL, MongoDB, Redis, Kafka; waits until healthy
make topics                     # create the 21 topics and 21 dead-letter topics
make services-up                # every API, worker, relay and AI agent (list below)
make services-status            # check what is running
cd frontend && npm install && npm run dev    # the web app on http://localhost:5173
```

The AI agents call a local model through **Ollama** (not in Docker): install it, run `ollama pull qwen3:8b`, and keep it
running. `.env` sets `OLLAMA_URL=http://localhost:11434` and `OLLAMA_MODEL=qwen3:8b`. If the model is slow or missing,
the request parser falls back to deterministic rules and says so on the task page.

`make services-logs` follows every log (they live in `.run/`, git-ignored). `make services-down` stops the services
gracefully; `make down` stops Docker and keeps the data. `make wipe` **deletes all data volumes**.
Host ports: MySQL **3307**, Redis **6380**, MongoDB 27017, Kafka 9092 (edit `.env` if one is taken).

## What runs

| Process | Port | Role |
|---|---|---|
| user-service | 8001 | Guest and host accounts, profiles, login |
| property-service | 8002 | Listings, search (Redis cache-aside), availability, saved properties |
| booking-service | 8003 | Booking requests, approve, decline, cancel; waitlist |
| messaging-service | 8004 | Guest and host conversations |
| review-service | 8005 | Reviews and host replies |
| analytics-service | 8006 | Guest, host, platform and AI dashboards |
| ai-service | 8007 | AI request intake, task status, approvals |
| realtime-gateway | 8008 | WebSocket updates (booking status, messages, presence) |
| booking-worker, relays | | Consume booking events; outbox relays publish events after each commit |
| cache-invalidator, user-counter, rating and facts workers | | Keep the search cache, saved counts and ratings correct from Kafka events |
| agent-parser, matcher, value, risk, auditor, chair, explainer | | The AI debate; ai-recorder and ai-watchdog record steps and close stuck tasks |

Service details: `services/review-service/README.md`, `services/analytics-service/README.md`.

## Core challenges and where the proof is

| Challenge | Evidence |
|---|---|
| No double booking under concurrent requests | `docs/evidence/S5/` (50-way availability test) and the booking race tests |
| Kafka consumer recovery (outage, restart, duplicate, malformed event) | `docs/evidence/S9/` |
| Three concurrent AI debates | `tests/concurrency/test_concurrent_debates_real.py`, `docs/evidence/S14/` |
| Redis cache invalidation after a listing change | `docs/evidence/S2/us15-*`, `docs/evidence/perf/` |
| Agent timeout and partial result | `docs/evidence/S16/` |

## Tests

```bash
make test                       # unit tests (no Docker needed)
make test-services              # each service's tests (database tests skip if the database is not running)
make test-reliability           # the five reliability tests -> docs/evidence/S9/
cd frontend && npm test         # frontend unit and accessibility tests
```

Load tests (JMeter search plan, Locust, cache and index comparison) are described in `tests/performance/README.md`.
The AI evaluation benchmark (50 requests, 200 properties, hand labels) is in `evaluation/README.md`.

## Layout

```
frontend/                 React + Vite web app (pages, design system, e2e checks in frontend/e2e/)
services/                 one folder per API service (see the table above)
workers/                  Kafka consumers for properties, reviews and users
shared/event-contracts/   envelope schema, topics.yaml, payloads.yaml, validator (the contract: change by PR only)
shared/platform/          validating producer, resilient consumer, retry, DLQ, idempotency, outbox, step log
databases/mysql|mongodb/  creation scripts (run automatically on first container start)
evaluation/               AI recommendation benchmark and labels
tests/                    unit, integration, concurrency, failure-recovery and performance tests
docs/                     requirements, design, progress, evidence (docs/evidence/**)
```

## Rules of the road

See `docs/onboarding.md`: contracts are frozen; no feature is done without evidence; small pull requests from feature
branches; never commit secrets.
