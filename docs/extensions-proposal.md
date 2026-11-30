# 13.14 Team-Original Platform Extensions

Three original features the team proposed and then built. For each: purpose, user benefit, services and technologies,
implementation challenges, why it was feasible, how it is demonstrated, and the owner with the evidence of what was built.

---

## Extension 1: Waitlist with Auto-Offer

| | |
|---|---|
| **Purpose** | When a property is fully booked for the guest's dates, the guest joins a waitlist. If a confirmed reservation is later cancelled, the first eligible waiter with a fully available date range automatically gets a 15-minute offer to book the exact requested dates. |
| **User benefit** | Guests don't have to keep re-checking; hosts recover revenue from cancellations instead of leaving nights empty. |
| **Services / tech** | Booking Service (`/waitlist/join`, `/waitlist/leave`, `/waitlist/byGuest`, `/waitlist/accept`), a worker consuming `booking.cancelled` and reservation `availability.updated`, topics `waitlist.joined` / `waitlist.offered` / `waitlist.expired`, MySQL queue and offer state, property-service availability holds, authenticated WebSocket push, Analytics ingest. Joining records `guest_count` so acceptance can create a normal booking request. |
| **Implementation challenges** | (1) FIFO ordering by `joined_at`, enforced by MySQL. (2) A 15-minute property-service ledger hold prevents a later booking from taking an offered stay. Acceptance reuses that active reservation ID; expired or withdrawn offers release it. (3) A cancellation event can arrive before the cancellation releases its property ledger rows, so the worker also responds to the resulting reservation `availability.updated` event. (4) Duplicate events and competing workers must not create duplicate or out-of-order offers. (5) Expiry releases the hold and advances to the next eligible guest. |
| **Why feasible** | Reuses the cancellation event, idempotency table, calendar-night uniqueness, and WebSocket push that Tier A already builds. Net new: one table, one worker, ~3 endpoints, one UI button. Estimate about 1 day for minimum depth. |
| **Demo / evidence** | Cancel a booking -> waiter receives offer live -> accept confirms; concurrent new booking during the hold is rejected; duplicate `booking.cancelled` yields one offer. |
| **Owner and status** | Akanksha Shukla. Built (US-10, pull requests #101 and #107). Evidence: `docs/evidence/E1/us10/`. |

## Extension 2: "Why Not This Property?" Counterfactual Explainer

| | |
|---|---|
| **Purpose** | After a recommendation, the guest picks any property that was *not* recommended and asks why. The system answers using the stored debate and a deterministic re-scoring, and shows what would have to change (e.g. "price $40 lower" or "host response rate above 80 %") for it to win. |
| **User benefit** | Trust and transparency: guests see the actual trade-offs instead of a black box; also helps hosts understand ranking. |
| **Services / tech** | AI Agent Service (new `GET /ai/tasks/{task_id}/why-not/{property_id}`), MongoDB debate/trace records, deterministic scoring module (same one the Matching/Risk agents use), Explanation Skill (Qwen) used **only to phrase** the already-computed evidence, React comparison panel. |
| **Implementation challenges** | (1) Answer must be **grounded in stored evidence**: compute the per-factor score gap deterministically; the LLM may only paraphrase (supports 13.6 "separate measured evidence from generated explanation"). (2) Finding the minimal change that flips the ranking (simple one-factor search over weights/attributes). (3) Handling properties filtered out by hard constraints (dates/capacity) vs. outscored. |
| **Why feasible** | No new infrastructure; it reads Mongo records and calls code that already exists. Estimate about 0.5-1 day. |
| **Demo / evidence** | Pick a runner-up from a real debate -> shows factor-by-factor deltas pulled from stored messages, plus the weight/price change that would flip the result; re-run confirms the flip. |
| **Owner and status** | Kshitija Shinde. Built as the API and a check script (US-32, pull request #120); the comparison panel in the web app is not built. Evidence: `docs/evidence/E2/us32/`. |

## Extension 3: Live Viewer Presence on Listings

| | |
|---|---|
| **Purpose** | A listing page shows how many guests are viewing it right now and warns "Another guest is viewing these dates" when someone else is in the booking step. |
| **User benefit** | Guests understand demand and avoid wasted effort on dates likely to be taken; it ties directly into the real-time booking-state feature (13.4). |
| **Services / tech** | Property Service WebSocket endpoint, **Redis** keys with TTL/heartbeats (`presence:{property_id}` sorted set), `property.viewed` Kafka events (already needed for the host funnel), Analytics ingest, React presence badge. |
| **Implementation challenges** | (1) **Counter drift** when browsers close without a goodbye -> heartbeat + TTL expiry. (2) Redis unavailable -> degrade gracefully (hide badge, never fail the page). (3) Privacy: only counts, never identities. (4) Not double counting the same guest in two tabs. |
| **Why feasible** | Redis and WebSocket infrastructure are already built for Core #4 and R-13.4; this adds one sorted-set pattern and a badge. Estimate about 0.5 day. |
| **Demo / evidence** | Open the listing in two browsers -> count updates live; close one -> count falls within TTL; stop Redis -> page still works with no badge. |
| **Owner and status** | Pragya Apurva. Built (US-17, pull requests #105 and #114); as built, presence runs in the realtime-gateway with Redis keys rather than in the property service. Evidence: `docs/evidence/S4/us17-*`. |

---

## Alternates (swap in if you prefer different ideas)

| Alt | Idea | Why it's a good alternate |
|---|---|---|
| E-A | **Saved-property alerts**: notify on price drop or reopened dates | Reuses `property.updated` + cancellation events; cheap |
| E-B | **Host price suggestion with human approval** | Showcases the harness approval gate; needs more data realism |
| E-C | **Host reliability score** (stream-computed from response time + cancellations) | Feeds the Risk agent; connects to fairness tests |

## Constraints we applied

- None duplicates the professor's example *changes* (pet-friendly filter, cancellation rules, min host rating, weights) or example features 13.1-13.12.
- Each extension touches at least two of Kafka / Redis / MySQL / MongoDB / WebSocket so the build also strengthens the evidence for the core challenges.
- If the schedule slips, cut order for extensions: E3 presence first, E2 second, E1 last (E1 has the strongest distributed-systems story).

## Where this plugs into the requirements

R-13.14a (proposal) and the team's choice to build them. Build status is tracked in `project-progress.md`.
