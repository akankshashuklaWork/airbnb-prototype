# Airbnb Prototype

*A distributed rental & booking platform — SJSU Distributed Systems course project.*

> **Disclaimer:** this is an educational prototype in the style of a vacation-rental marketplace. It is not affiliated with, endorsed by, or sponsored by Airbnb, Inc. It uses no Airbnb logo, brand assets, photos, code or copy.

SJSU Distributed Systems group project — a three-tier, event-driven, Airbnb-*style* (original, not affiliated) rental
marketplace: React client · REST microservices · Apache Kafka · MySQL + MongoDB + Redis · multi-agent AI recommendation
debate. **Demo: Mon 2026-11-30.**

> Status: **S0 walking skeleton** (infrastructure, shared event contracts, Kafka failure-handling library). Nothing else
> is built yet. See `docs/project-progress.md` for what is done **and verified**.

## Documents (start here)
| Read | For |
|---|---|
| `docs/onboarding.md` | **New or returning?** How to join, work, and resume; the rules everyone follows |
| `docs/stage-1-requirements-analysis.md` | Scope, plan, risks, decisions |
| `docs/architecture.md` (+ `architecture-decisions.md`) | How the system works; "ten ideas to understand first" |
| `docs/kafka-event-contracts.md`, `docs/api-specification.md`, `docs/database-design.md` | The contracts everyone codes against |
| `docs/requirements.md`, `docs/user-stories.md`, `docs/ui-spec.md` | Requirements, stories/owners, UI direction |

## Quick start (macOS, Docker Desktop with **≥ 16 GB** memory)
```bash
cp .env.example .env            # local dev placeholders only
make venv                       # Python 3.12 virtualenv + dev dependencies (uses uv if installed, else python3.12 -m venv)
make up                         # MySQL, MongoDB, Redis, Kafka — waits until healthy
make topics                     # create the 21 topics + 21 dead-letter topics
make test                       # unit tests (no Docker needed)
make test-services              # each service's tests (database tests skip if the database is not running)
make smoke                      # S0 evidence against the real broker -> docs/evidence/S0/
make services-up                # user :8001, property :8002, booking :8003, booking-worker, both outbox relays and the realtime gateway :8008, in the background
```
`make services-status` shows what is running, `make services-logs` follows every log (they live in `.run/`, git-ignored) and
`make services-down` stops them gracefully (the worker finishes its message and commits its offset first). Run `make up` and
`make topics` before `make services-up`; it refuses to start, and says why, if MySQL or Kafka are not reachable. The first time
the booking-worker starts on a Kafka that still holds old test messages it replays them, which takes a minute.
Host ports: MySQL **3307**, Redis **6380**, MongoDB 27017, Kafka 9092 (3306/6379 are often already taken — edit `.env` if needed).
`make down` stops everything (data kept). `make wipe` **deletes all data volumes**.

## Layout
```
shared/event-contracts/   envelope schema, topics.yaml, payloads.yaml, validator  (the contract — change by PR only)
shared/platform/          validating producer, resilient consumer, retry, DLQ, idempotency, step log
databases/mysql|mongodb/  creation scripts (run automatically on first container start)
services/ workers/ frontend/ evaluation/   (empty until each owner's slice lands)
tests/{unit,integration,concurrency,failure-recovery,performance}/
docs/                     requirements, design, evidence (docs/evidence/**)
```

## Rules of the road
See `CLAUDE.md` (also the working agreement for humans): contracts are frozen; no feature is "done" without evidence;
small PRs from feature branches; never commit secrets.
