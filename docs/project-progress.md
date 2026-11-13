# Project Progress Tracker

_Last updated: 2026-11-12 · Nothing below is marked complete without linked evidence._

## Stage status

| Stage | Name | Status | Approved by team? |
|---|---|---|---|
| 1 | Requirements analysis & scope (v3: 13-day plan, demo Wed 2026-11-25) | ✅ Approved 2026-11-12 | Yes |
| 2 | SRS (`docs/requirements.md`, 123 requirements) | 🟨 Drafted — awaiting review | — |
| 3 | User stories, ownership, sprints (`docs/user-stories.md`) | 🟨 Drafted — **capacity gap flagged** | — |
| 4 | UI/UX (`docs/ui-spec.md`) | 🟨 Drafted — awaiting review | — |
| 5 | Architecture (`docs/architecture.md`, `docs/architecture-decisions.md`) | 🟨 Drafted — awaiting review | — |
| 6 | Database design (`docs/database-design.md`) | 🟨 Drafted — **SQL/JS not yet executed** | — |
| 7 | REST + Kafka contracts (`docs/api-specification.md`, `docs/kafka-event-contracts.md`) | 🟨 Drafted — awaiting review | — |
| 8 | Repo & dev environment | ⬜ | — |
| 9 | Vertical slices | ⬜ | — |
| 10 | Redis | ⬜ | — |
| 11 | Kafka + Agentic AI | ⬜ | — |
| 12 | Docker | ⬜ | — |
| 13 | Testing / CI / perf | ⬜ | — |
| 14 | Dashboards / demo (AWS = stretch) | ⬜ | — |

## Design Pack (Stages 2–7) — submitted for review 2026-11-12

| Document | Verified so far |
|---|---|
| `docs/requirements.md` | Row count by script (123); parent-coverage check pending (Day 3) |
| `docs/user-stories.md` | Estimates summed by script: 62.0 A+B days vs ≈ 42–45 capacity — **gap, see §2** |
| `docs/ui-spec.md` | Reviewed against API routes by hand only |
| `docs/architecture.md`, `docs/architecture-decisions.md` | Diagrams not rendered/checked yet; measured infra memory added (≈ 1.1 GiB for 4 containers) |
| `docs/database-design.md` | **Scripts executed on real MySQL 8.0.46 / MongoDB 7 (2026-11-12):** 21 tables, 16 collections, 11 constraint violations rejected as designed, service-user isolation proven — `docs/evidence/S0/databases-*.txt` |
| `docs/api-specification.md` | All 40 professor endpoints + WS present (checked by script) |
| `docs/kafka-event-contracts.md` | 21 topics + 21 DLQs created on a real broker; envelope + 25 payload schemas validated by 85 unit tests; negative cases proven; smoke test 9/9 — `docs/evidence/S0/smoke-*.json` |

## Vertical slice tracker

| Slice | Owner | Requirement IDs | Status | Depends on | PRs | Commits | Tests | Evidence | Blockers |
|---|---|---|---|---|---|---|---|---|---|
| S0 Walking skeleton | Akanksha (lead) + all | R-1.1, R-6.12–6.14 | ✅ **Verified 2026-11-12.** Local: infra healthy; 105 tests pass (85 event/Kafka unit + 19 REST-kit + 1 real-Kafka); 42 topics; DB constraints proven; smoke 9/9; template service answers over real HTTP. **GitHub:** private repo `akankshashuklaWork/airbnb-prototype`; first CI run on `main` **succeeded, 3/3 jobs** (lint + unit, dependency scan, integration with real MySQL/MongoDB/Redis/Kafka; evidence uploaded as an artifact). **Known follow-ups:** CI actions emit a Node.js 20 deprecation warning (bump action versions later); Starlette test-client `httpx2` warning; teammates not yet added; `main` not yet protected; Mongo `step_log` sink and Dockerfiles (Stage 12) still to do |
| S1 Profiles | Pragnaya | R-4.1, R-4.2, R-5.1.1, R-6.1 | ⬜ | S0 | — | — | — | — | — |
| S2 Listings | Kshitija | R-4.3, R-5.2.1–2, R-6.2 | ⬜ | S0, S1 | — | — | — | — | — |
| S3 Search | Kshitija | R-5.1.2, R-9.1, R-9.5, R-13.8 | ⬜ | S2 | — | — | — | — | — |
| S4 Redis | Kshitija | R-13.9 | ⬜ | S3 | — | — | — | — | — |
| S5 Availability | Kshitija | R-4.7, R-13.3 | ⬜ | S2 | — | — | — | — | — |
| S6 Reservation request | Akanksha | R-4.4, R-6.3, R-6.10, R-13.4 | ⬜ | S0, S5 | — | — | — | — | — |
| S7 Approve/decline/cancel | Akanksha | R-5.2.4, R-10.2, R-10.6 | ⬜ | S6 | — | — | — | — | — |
| S8 Double-booking | Akanksha | R-13.1, R-10.5 | ⬜ | S6 | — | — | — | — | — |
| S9 Consumer recovery | Akanksha | R-13.2, R-9.4, R-9.6, R-10.7 | ⬜ | S6 | — | — | — | — | — |
| S10 Messaging | Pragnaya | R-4.5, R-6.4 | ⬜ | S1 | — | — | — | — | — |
| S11 Reviews | Pragnaya | R-4.6, R-6.5 | ⬜ | S6 | — | — | — | — | — |
| S12 Analytics | Pragnaya (ingest) + all panels | R-6.6, R-8.* | ⬜ | all (events) | — | — | — | — | — |
| S13 AI parse + match | Pagya | R-7.1, R-7.3, R-7.15–7.18 | ⬜ | S2, S5 | — | — | — | — | — (local Qwen decided) |
| S14 Debate | Pagya | R-7.2, R-7.4–7.5, R-7.8–7.14, R-13.5, R-13.11 | ⬜ | S13, S11 | — | — | — | — | — |
| S15 Approval + trace UI | Apporva | R-7.6, R-7.21, R-7.25–7.31, R-13.6 | ⬜ | S14 | — | — | — | — | — |
| S16 Harness / reflection / improvement | Apporva | R-7.32–7.41, R-13.7, R-13.10 | ⬜ | S14 | — | — | — | — | — |

## Owners (draft — swap freely) and extensions

| Role | Person | Slices | Core challenge | Extension to build |
|---|---|---|---|---|
| M1 Identity & Communication | Pragnaya | S1, S10, S11, analytics ingest | — | E1 Waitlist with Auto-Offer |
| M2 Property & Search | Kshitija | S2, S3, S4, S5 | #4 Redis, §13.3, §13.8 | E3 Live Viewer Presence |
| M3 Booking & Distributed Reliability | Akanksha | S6, S7, S8, S9, realtime gateway, event-contracts lib | #1 double-booking, #2 consumer recovery, §13.4 | — |
| M4 AI Debate Core | Pagya | S13, S14 | #3 three concurrent debates, §13.5, §13.6 | E2 "Why Not This Property?" |
| M5 Harness, Evaluation & Quality | Apporva | S15, S16, benchmark, perf (Locust) | #5 agent timeout, §13.7 | — |

Extensions are built Days 9–11 after Tier A is stable; details in `extensions-proposal.md`.

| Extension | Owner | Status | Test | Evidence |
|---|---|---|---|---|
| E1 Waitlist with Auto-Offer | Pragnaya | ⬜ | — | — |
| E2 "Why Not This Property?" | Pagya | ⬜ | — | — |
| E3 Live Viewer Presence | Kshitija | ⬜ | — | — |

## Mandatory core challenges (R-13.14b)

| Core feature | Owner | Strategy ADR | Repro script | Evidence collected | Verified |
|---|---|---|---|---|---|
| #1 Double-booking | Akanksha | ⬜ | ⬜ | ⬜ | ⬜ |
| #2 Consumer recovery | Akanksha | ⬜ | ⬜ | ⬜ | ⬜ |
| #3 Three concurrent debates | Pagya | ⬜ | ⬜ | ⬜ | ⬜ |
| #4 Redis invalidation | Kshitija | ⬜ | ⬜ | ⬜ | ⬜ |
| #5 Agent timeout | Apporva | ⬜ | ⬜ | ⬜ | ⬜ |

## Team-selected feature status (document completed ones with evidence)

| Feature | Planned? | Done? | Evidence |
|---|---|---|---|
| §13.3 availability conflicts | Yes | ⬜ | — |
| §13.4 real-time booking state | Yes | ⬜ | — |
| §13.5 disagreement | Yes | ⬜ | — |
| §13.6 explainable comparison | Yes | ⬜ | — |
| §13.7 fairness tests | Yes | ⬜ | — |
| §13.8 search-strategy experiment | Yes | ⬜ | — |
| Extensions E1 / E2 / E3 | Yes (build, minimum depth) | ⬜ | — |

## Open items
Awaiting team approval of Stage 1 v3 (Python-only backend, Design Pack gating, owner mapping, extensions). Before Day 2: Docker memory → 16 GB, GitHub repo created by Akanksha, Python 3.12 + Ollama on all laptops.

**Key dates:** demo Wed 2026-11-25 · feature freeze Mon 2026-11-23 noon · integration milestone 1 Thu 2026-11-19 · labels complete Thu 2026-11-19.
