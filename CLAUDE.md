# CLAUDE.md — project guide for Claude Code and for the team

## What this is
SJSU Distributed Systems group project: Airbnb-style rental platform with Kafka, MySQL, MongoDB, Redis and a multi-agent AI
recommendation debate. Demo **Mon 2026-11-30**. Team: P1, P2, P3, P4, P5 (owners M1–M5 in
`docs/user-stories.md` 4). Source of truth for requirements: the professor's brief, mapped in `docs/requirements-traceability.md`.

## Working agreements (non-negotiable)
1. **Git: never add Claude/AI attribution** — no `Co-Authored-By` trailer, no "Generated with…" footer in commits, PR
   descriptions or pushes. Plain commit messages. Commit under the user's own identity; never edit git config.
2. **Evidence or it didn't happen.** A feature is not done until its test ran and the output is saved under
   `docs/evidence/<slice>/`. Never invent logs, metrics, offsets, screenshots or benchmark numbers. Say plainly when
   something is unverified.
3. **Contracts are frozen** (`docs/api-specification.md`, `docs/kafka-event-contracts.md`, `docs/database-design.md`,
   `shared/event-contracts/`). Change them by PR and tell every owner. Professor endpoint names are preserved verbatim.
4. **Vertical slices**, small PRs (< 400 lines) from `feature/<slice>-<topic>` branches; one reviewer; no force-push to `main`.
5. **Teach while building.** The team must understand every slice (professor's 13.15). Explain the *why*, name the rejected
   alternative, keep the "defend it" card current. Owners write/understand their own slice.
6. **Secrets never in git.** `.env` is ignored; `.env.example` holds dev placeholders only.
7. **Frontend:** Airbnb-*inspired*, never copied. The project is named **"Airbnb Prototype"** (plain text only, with the unaffiliated disclaimer); no Airbnb logo, typeface, brand assets, photos or copy — own icon, Lucide icons, own copy, generated images. Before implementing any page
   write its page brief (`docs/ui-spec.md` 10). Accessibility is a release gate.
8. **Distributed-systems rules:** every Kafka message uses the shared envelope; validate before publish and after consume;
   consumers are idempotent; commit offsets only after handling; poison messages go to `<topic>.dlq`; no direct agent-to-agent HTTP.

## Commands
`make venv` · `make up` · `make topics` · `make test` · `make smoke` · `make lint` · `make down` · `make wipe` (destructive)

## Stack
Python 3.12 + FastAPI (all backend) · React + TypeScript + Tailwind · MySQL 8 · MongoDB 7 · Redis 7 · Apache Kafka 3.8 (KRaft,
single broker) · Docker Compose · local Qwen via Ollama (`qwen3:8b`, parsing/explanations only — scoring is deterministic) ·
Apache JMeter 5.6.3 for load tests (`tests/performance/jmeter/`, evidence index `docs/evidence/perf/README.md`).

## Where things live
`shared/event-contracts` (envelope, topics.yaml, payloads.yaml) · `shared/platform` (producer/consumer/retry/DLQ) ·
`databases/` · `services/` · `workers/` · `frontend/` · `tests/` · `docs/`. Progress: `docs/project-progress.md`.
