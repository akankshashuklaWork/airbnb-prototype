# Kafka Event Contracts (Design Pack — Stage 7)

**Status:** DRAFT v1 for team review · **Traces to:** R-6.8–6.17, R-7.12, R-10.2–10.4, R-13.2, R-13.11 · **Frozen at:** end of Day 2 review (changes after that need a PR + notice to all owners)

This document is the contract between the five of you. If your code publishes or consumes something not described here, update this file first.

---

## 1. Shared envelope (mandatory — R-6.12)

Every Kafka message value is **one JSON object with exactly these seven fields** (`additionalProperties: false`). Anything else you want to send goes in `payload`; metadata that is not part of the business event (schema version, retry attempt, source service) goes in **Kafka headers**.

```json
{
  "event_type": "booking.requested",
  "trace_id": "trace-8f1c2e9a-4b0d-4e61-9a1b-5d3c7e2f1a90",
  "timestamp": "2026-11-16T18:30:12.481Z",
  "actor_id": "guest-3a7b9c10",
  "entity": { "entity_type": "reservation", "entity_id": "reservation-52c1d0aa" },
  "payload": { "property_id": "property-91ab34cd" },
  "idempotency_key": "booking-request-7d9e6c1e-2f3a-4c55-8d90-0a1b2c3d4e5f"
}
```

### 1.1 JSON Schema (`shared/event-contracts/envelope.schema.json`)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "KafkaEnvelope",
  "type": "object",
  "required": ["event_type","trace_id","timestamp","actor_id","entity","payload","idempotency_key"],
  "additionalProperties": false,
  "properties": {
    "event_type":  { "type": "string", "pattern": "^[a-z][a-z0-9_]*(\\.[a-z0-9_]+)+$", "maxLength": 100 },
    "trace_id":    { "type": "string", "pattern": "^trace-[A-Za-z0-9-]{8,64}$" },
    "timestamp":   { "type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}(\\.\\d{1,6})?Z$" },
    "actor_id":    { "type": "string", "minLength": 3, "maxLength": 64 },
    "entity": {
      "type": "object", "required": ["entity_type","entity_id"], "additionalProperties": false,
      "properties": {
        "entity_type": { "enum": ["guest","host","property","availability","reservation","thread","message","review","waitlist_entry","ai_task","plan","approval","dead_letter"] },
        "entity_id":   { "type": "string", "minLength": 3, "maxLength": 64 }
      }
    },
    "payload":         { "type": "object" },
    "idempotency_key": { "type": "string", "minLength": 8, "maxLength": 200 }
  }
}
```

### 1.2 Rules beyond the JSON Schema (all enforced in `shared/event-contracts` — one validator used by every service)

| # | Rule | Why |
|---|---|---|
| E1 | `event_type` **equals the topic name or starts with `<topic>.`** (e.g. topic `debate.round.2` → `debate.round.2.vote`) | R-6.12: "matches the topic naming convention or is derivable from the topic" |
| E2 | `payload` must validate against the **per-`event_type` payload schema** in 3 (`shared/event-contracts/payloads/<event_type>.schema.json`) | Catches wrong/missing fields, not just wrong envelope |
| E3 | `timestamp` is UTC with `Z` | R-6.12 |
| E4 | `trace_id` is created **once** at the workflow's origin (REST request or AI request) and copied unchanged into every downstream event | R-6.12, R-7.13 |
| E5 | `actor_id` ∈ `guest-…`, `host-…`, `svc-<service-name>` (e.g. `svc-booking-worker`), `agent-<name>`, `system` | Who is responsible |
| E6 | Producers validate **before** `produce()`; consumers validate **after** `poll()` and before any side effect | R-6.13 |
| E7 | Invalid message → never processed; goes to `<topic>.dlq` (see 6); counted as a **rejected envelope** | R-6.14, R-6.16 |
| E8 | Message **key** is set per topic (2) | Ordering + trace isolation |

### 1.3 Headers (not part of the envelope)

| Header | Set by | Meaning |
|---|---|---|
| `schema_version` | producer | `1` for now |
| `source_service` | producer | e.g. `booking-service` |
| `attempt` | retry logic | 1-based processing attempt (only on re-publish to DLQ) |

### 1.4 ID formats

`<prefix>-<uuid4>` with prefixes: `guest-`, `host-`, `property-`, `reservation-`, `availability-`, `thread-`, `message-`, `review-`, `waitlist-`, `task-`, `plan-`, `pool-`, `approval-`, `trace-`. These are `VARCHAR(48)` in MySQL and strings in MongoDB. (Short examples above are illustrative.)

---

## 2. Topic registry

Partitions = 3 for all main topics (enables the consumer-scaling experiment R-9.4), replication 1 (single local broker), retention 7 days. Every consumed topic also has a `<topic>.dlq` (1 partition). Topics are created by `scripts/create_topics.py` from `shared/event-contracts/topics.yaml` (the machine-readable copy of this table) — **auto-create is disabled** so typos fail loudly.

### 2.1 Domain topics

| Topic | Key | Producer(s) | Consumer groups |
|---|---|---|---|
| `property.viewed` | `property_id` | analytics-service (from `POST /events/ingest`) | `analytics-logger` |
| `property.saved` | `property_id` | property-service (outbox) | `user-counter`, `analytics-logger` |
| `property.updated` | `property_id` | property-service (outbox) | `property-cache-invalidator`, `analytics-logger`, `realtime-gw-*` |
| `availability.updated` | `property_id` | property-service (outbox) | `property-cache-invalidator`, `analytics-logger`, `realtime-gw-*` |
| `booking.requested` | `property_id` | booking-service **API** | `booking-worker`, `analytics-logger` |
| `booking.pending` | `property_id` | booking-worker (outbox) | `realtime-gw-*`, `analytics-logger` |
| `booking.rejected` | `property_id` | booking-worker (outbox) | `realtime-gw-*`, `analytics-logger` |
| `booking.approved` | `property_id` | booking-service API (host approve) / booking-worker (instant book) (outbox) | `user-counter`, `review-reservation-facts`, `realtime-gw-*`, `analytics-logger` |
| `booking.declined` | `property_id` | booking-service API (host decline, or auto-decline on conflict) (outbox) | `realtime-gw-*`, `analytics-logger` |
| `booking.cancelled` | `property_id` | booking-service API (outbox) | `user-counter`, `review-reservation-facts`, `waitlist-worker`, `realtime-gw-*`, `analytics-logger` |
| `message.sent` | `thread_id` | messaging-service | `realtime-gw-*`, `analytics-logger` |
| `review.created` | `property_id` | review-service | `property-rating-updater`, `analytics-logger` |
| `review.responded` | `property_id` | review-service | `analytics-logger` |
| `waitlist.joined` | `property_id` | booking-service (waitlist module, E1) | `analytics-logger` |
| `waitlist.offered` | `property_id` | waitlist-worker (E1) | `realtime-gw-*`, `analytics-logger` |
| `waitlist.expired` | `property_id` | waitlist-worker (E1) | `waitlist-worker`, `analytics-logger` |

*`payment.completed` (listed as an example by the professor) is intentionally not implemented — assumption G3.*

### 2.2 AI topics (key = `trace_id` on all five — ADR-005)

| Topic | Producer(s) | Consumer groups |
|---|---|---|
| `ai.requests` | ai-api (`created`), agent-parser (`parsed`) | `agent-parser`, `agent-chair`, `agent-matcher`, `agent-risk`, `agent-value`, `ai-recorder`, `analytics-logger` |
| `debate.round.0` | agent-matcher, agent-risk, agent-value | `agent-chair`, `ai-recorder`, `ai-ws-*`, `analytics-logger` |
| `debate.round.1` | agent-chair | `agent-matcher`, `agent-risk`, `agent-value`, `agent-auditor`, `ai-recorder`, `ai-ws-*`, `analytics-logger` |
| `debate.round.2` | agent-matcher, agent-risk, agent-value, agent-auditor | `agent-chair`, `ai-recorder`, `ai-ws-*`, `analytics-logger` |
| `ai.results` | agent-chair (`final`), agent-explainer (`explained`), ai-api (`approval`) | `agent-explainer`, `booking-ai-approvals`, `ai-recorder`, `ai-ws-*`, `analytics-logger` |

**Isolation rule (R-7.8):** in Round 0 the three analysis agents subscribe to `ai.requests` and `debate.round.1` **only**. They do not subscribe to `debate.round.0`, so they physically cannot see each other's opinions. The chair puts any evidence an agent needs into the challenge message.

**Concurrent debates and trace isolation (R-13.11, US-31):** every AI message is keyed by `trace_id`, so all messages of one debate land on one partition in order, while different debates spread over the 3 partitions and run side by side. The correlation id is the `trace_id` in the envelope plus `task_id` in the payload; the idempotency key always starts with `<event_type>-<task_id>`. The harness looks up the task by `trace_id` before an agent runs and rejects any output whose `trace_id`, `task_id` or property ids do not belong to that task's pool snapshot (`check_output`). Each chair keeps per-task state (`ai_tasks.chair`) under a per-task lock, so one chair process can run many debates at once without mixing them. Proof: `python -m app.harness.debate_check run --debates 3 --contamination` (from `services/ai-service`) starts three debates at the same moment, audits every stored message of each trace (foreign trace, task, key, pool, property, evidence reference, duplicate vote), replays each decision from the stored messages and checks that a forged message naming another debate's property is detected; `python -m app.harness.debate_check audit --recent 50` replays the last 50 decided tasks.

> Group names ending `-*` use a **unique group id per running instance** (e.g. `realtime-gw-<uuid>`) so each instance receives *every* message (broadcast). All other groups share one id, so partitions are *split* among instances (scale-out). This difference is exactly the "consumer groups" concept the professor wants explained.

---

## 3. Event catalogue (payload schemas)

Notation: `*` = required, `?` = optional. Dates are `YYYY-MM-DD`; money is decimal US dollars as a JSON number with 2 decimals (`189.00`). A `payload` may carry extra fields only if listed here.

### 3.1 Booking family

**`booking.requested`** — entity `reservation` — idempotency_key = `booking-request-<Idempotency-Key header>`
`reservation_id*`, `property_id*`, `guest_id*`, `check_in*`, `check_out*`, `guest_count*`, `guest_message?`, `ai_task_id?` (if the booking came from an approved AI recommendation)

**`booking.pending`** — worker validated; awaiting host — idempotency_key = `booking.pending-<reservation_id>`
`reservation_id*`, `property_id*`, `guest_id*`, `host_id*`, `check_in*`, `check_out*`, `guest_count*`, `price_breakdown*` {`nights`,`nightly_price`,`subtotal`,`cleaning_fee`,`service_fee`,`total`,`currency`}, `status*="PENDING"`

**`booking.rejected`** — worker could not accept — idempotency_key = `booking.rejected-<reservation_id>`
`reservation_id*`, `property_id*`, `guest_id*`, `check_in*`, `check_out*`, `reason_code*` ∈ {`PROPERTY_NOT_FOUND`,`PROPERTY_INACTIVE`,`CAPACITY_EXCEEDED`,`DATES_UNAVAILABLE`,`DUPLICATE_REQUEST`,`INVALID_AI_APPROVAL`}, `reason*` (`DUPLICATE_REQUEST` = same guest already has a PENDING/CONFIRMED reservation overlapping these dates for this property, under a *different* idempotency key)

**`booking.approved`** (reservation is now CONFIRMED) — idempotency_key = `booking.approved-<reservation_id>`
`reservation_id*`, `property_id*`, `host_id*`, `guest_id*`, `check_in*`, `check_out*`, `guest_count*`, `total*`, `nights*`, `city*`, `instant_book*` (bool), `approved_by*` (host id or `system-instant-book`)

**`booking.declined`** — idempotency_key = `booking.declined-<reservation_id>`
`reservation_id*`, `property_id*`, `guest_id*`, `host_id*`, `check_in*`, `check_out*`, `reason_code*` ∈ {`HOST_DECLINED`,`DATES_NO_LONGER_AVAILABLE`}, `reason?`

**`booking.cancelled`** — idempotency_key = `booking.cancelled-<reservation_id>-<previous_status>`
`reservation_id*`, `property_id*`, `guest_id*`, `host_id*`, `check_in*`, `check_out*`, `previous_status*` ∈ {`PENDING`,`CONFIRMED`}, `cancelled_by*` (`guest`|`host`), `cancellation_reason?` (required if `cancelled_by=host`), `nights_released*` (bool)

### 3.2 Property family

**`property.viewed`** — idempotency_key = `view-<session_id>-<property_id>-<minute bucket>`
`property_id*`, `host_id*`, `city*`, `property_type*`, `viewer_id?` (guest id or null), `source*` ∈ {`search`,`detail`,`ai_recommendation`}

**`property.saved`** — idempotency_key = `property.saved-<guest_id>-<property_id>-<saved|unsaved>-<n>` where *n* is a per-pair counter
`property_id*`, `guest_id*`, `action*` ∈ {`saved`,`unsaved`}

**`property.updated`** — idempotency_key = `property.updated-<property_id>-v<row_version>`
`property_id*`, `host_id*`, `city*`, `changed_fields*` (array), `old?` and `new?` (objects with the changed scalar fields, e.g. `nightly_price`), `row_version*` (int)

**`availability.updated`** — idempotency_key = `availability.updated-<property_id>-v<availability_version>`
`property_id*`, `city*`, `action*` ∈ {`BLOCK`,`UNBLOCK`,`RESERVE`,`RELEASE`}, `start_date*`, `end_date*` (end exclusive), `availability_version*`, `reservation_id?`, `source*` ∈ {`HOST`,`RESERVATION`}

### 3.3 Messaging, reviews, waitlist

**`message.sent`** — `message_id*`, `thread_id*`, `sender_id*`, `receiver_id*`, `sender_role*` ∈ {`guest`,`host`}, `property_id?`
**`review.created`** — `review_id*`, `reservation_id*`, `property_id*`, `guest_id*`, `host_id*`, `rating*` (1–5)
**`review.responded`** — `review_id*`, `property_id*`, `host_id*`
**`waitlist.joined`** (E1) — `waitlist_id*`, `property_id*`, `guest_id*`, `check_in*`, `check_out*`
**`waitlist.offered`** (E1) — `waitlist_id*`, `property_id*`, `guest_id*`, `check_in*`, `check_out*`, `offer_expires_at*`, `triggered_by_reservation_id*`
**`waitlist.expired`** (E1) — `waitlist_id*`, `property_id*`, `guest_id*`, `reason*` ∈ {`OFFER_TIMEOUT`,`DATES_TAKEN`}

### 3.4 AI family (all use `trace_id` = the AI task's trace, entity `ai_task`/`plan`)

**`ai.requests.created`** — producer ai-api — idempotency_key = `ai.requests.created-<task_id>`
`task_id*`, `guest_id*`, `request_text*`, `max_results?` (default 10), `disable_auditor?` (bool, benchmark only), `inject_fault?` ∈ {`delay:<agent>:<seconds>`, `invalid:<agent>`, `drop:<agent>`} (demo/test only, ignored unless `AI_FAULT_INJECTION=1`)

**`ai.requests.parsed`** — producer agent-parser — idempotency_key = `ai.requests.parsed-<task_id>`
`task_id*`, `requirements*` {`city?`,`check_in?`,`check_out?`,`nights?`,`guests?`,`max_price_per_night?`,`min_rating?`,`required_amenities`(array, always present, may be empty),`property_types`(array, always present, may be empty),`soft_preferences`(array, always present, may be empty; values only from {`quiet`,`downtown`,`walkable`,`pet-friendly`,`family-friendly`,`near transit`})}, `pool_id*`, `pool_size*`, `parser*` {`method`∈{`llm`,`rules`},`model?`,`version`}, `warnings?`

**Consumers must handle `pool_size: 0`** (nothing to rank; read `warnings` for why) and a missing `city` or `guests`. The parser does not invent a city or guest count. If either is missing or invalid, or explicitly requested dates are invalid or cannot be resolved, it does not search for properties and returns an empty pool with a warning. If Ollama is unavailable or returns invalid data, the parser uses deterministic rules and records `method:"rules"`.

**`debate.round.0.opinion`** — producers matcher/risk/value — idempotency_key = `debate.round.0.opinion-<task_id>-<agent>`
`task_id*`, `round*=0`, `agent*` ∈ {`matcher`,`risk`,`value`}, `agent_version*` (e.g. `matcher-v1`), `pool_id*`, `ranking*` (array ≤10 of {`property_id*`,`score*`(0 to 1),`factors*`(object of named 0 to 1 weighted contributions that sum to `score`),`flags?`(array)}), `top1*` (property_id), `reasons*` (array of strings), `confidence*` (0 to 1), `reflection*` {`cycles`(int ≤1),`checks`(array of {`name`,`passed`,`note`}),`action`∈{`KEEP`,`REVISE`,`REJECT`},`reason?`(string),`revision?`{`dropped`(array of property_id),`checks`(array of {`name`,`passed`,`note`})}}. With live reflection on (matcher and risk, `AI_REFLECTION=on`, the default) `cycles` is 1 and `checks` are the five checks `constraint`, `evidence`, `risk`, `conflict`, `action` in that order; `revision` is present when one revision ran

**`debate.round.1.challenge`** — producer chair — idempotency_key = `debate.round.1.challenge-<task_id>-<challenge_id>`
`task_id*`, `round*=1`, `challenge_id*`, `to_agent*` ∈ {`matcher`,`risk`,`value`,`auditor`}, `kind*` ∈ {`DISAGREEMENT`,`AUDIT`}, `disagreement*` {`score`(0–1),`top1_by_agent`(object agent→property_id)}, `question*`, `subject_property_id*`, `rival_property_id?`, `consolidated_ranking*` (array of {`property_id`,`avg_score`}) , `evidence_refs*` (array of debate message ids), `respond_by*` (timestamp), `audit_context?` (object `{pool_id, requirements, properties[]}`: the request and the candidate facts the chair read from the stored pool; **only on the challenge to the auditor**, which needs them for the fairness audit, US-35)

**`debate.round.2.response`** — producers any challenged agent — idempotency_key = `debate.round.2.response-<task_id>-<challenge_id>`
`task_id*`, `round*=2`, `challenge_id*`, `agent*`, `answer*` (string), `evidence_refs*`, `factors_considered*` (object)

**`debate.round.2.vote`** — producers all agents that took part — idempotency_key = `debate.round.2.vote-<task_id>-<agent>`
`task_id*`, `round*=2`, `agent*`, `vote*` ∈ {`KEEP`,`SWITCH`,`ABSTAIN`}, `chosen_property_id?` (null when ABSTAIN), `reason*`, `evidence_refs*`

**`ai.results.final`** — producer chair — idempotency_key = `ai.results.final-<task_id>`
`task_id*`, `plan_id*`, `recommended_property_id*`, `runner_up_property_id?`, `confidence*`, `outcome*` ∈ {`CONSENSUS`,`RESOLVED_BY_RULE`,`DEADLOCK_FORCED`,`PARTIAL`,`NO_MATCH`}, `rationale*`(array), `risks*`(array), `dissent*`(array of {`agent`,`position`,`reason`}), `vote_tally*`, `missing_agents*`(array of {`agent`,`reason`}), `limitations*`(array), `decision_rule_applied*`, `availability_verified_at*`, `status*="AWAITING_APPROVAL"`, `decision_inputs?` {`pool_id`, `opinion_message_ids` (agent to message id), `challenge_message_ids`, `response_message_ids`, `vote_message_ids` (agent to message id), `available_property_ids`, `availability_checked`}: exactly what the chair decided from, so the decision can be replayed from stored messages (US-31)

**`ai.results.explained`** — producer agent-explainer — idempotency_key = `ai.results.explained-<task_id>`
`task_id*`, `explanation_text*`, `evidence_facts*` (array of {`fact`,`source_ref`}), `generated_by*` {`method`∈{`llm`,`template`},`model?`}

**`ai.results.approval`** — producer ai-api (when a human approves/edits/rejects) — idempotency_key = `ai.results.approval-<task_id>-<approval_id>`
`task_id*`, `approval_id*`, `decision*` ∈ {`APPROVED_AS_IS`,`EDITED`,`REJECTED`}, `recommended_property_id*`, `edited_text?`, `reason_category?`, `reason?`, `decided_by*`

---

## 4. Idempotency (R-10.2, R-6.15)

| Layer | Mechanism |
|---|---|
| REST write endpoints | Client sends `Idempotency-Key`; stored in `api_idempotency` with the response; replay returns the stored response (same status code) |
| Kafka consumers writing MySQL | `processed_events(consumer_group, idempotency_key)` primary key; the insert happens **in the same transaction** as the business write. Duplicate key ⇒ already done ⇒ ack and skip |
| Kafka consumers writing MongoDB | Unique index on `idempotency_key` in the target collection (insert duplicate ⇒ skip) |
| Producers (outbox) | Outbox row id + deterministic `idempotency_key`; relay may publish twice (at-least-once) — consumers dedupe |
| AI agents | `(trace_id, agent, round, kind)` unique in `debate_messages`; an agent that sees the same trigger twice re-emits nothing |

---

## 5. Retry policy (R-10.3)

| Failure class | Examples | Handling |
|---|---|---|
| **Permanent** | envelope invalid, payload schema invalid, unknown `event_type`, referenced entity cannot exist | **No retry** → DLQ immediately |
| **Transient** | MySQL deadlock / lock-wait / connection lost, HTTP 5xx/timeout from another service, Mongo unavailable | **3 attempts total**, in-process, backoff **0.5 s → 1 s → 2 s ± 20 % jitter** → then DLQ with `failure_reason` |
| **Business outcome** | dates unavailable, capacity exceeded | **Not a failure.** Process normally and emit the outcome event (`booking.rejected`) |

Offsets are committed **manually after** the message is fully handled (success **or** published to DLQ). `enable.auto.commit=false`. Each retry attempt and final outcome writes a `step_log` record (so retry counts appear on the Platform dashboard).

---

## 6. Dead-letter records (R-6.14)

Topic `<source_topic>.dlq`; the DLQ message **is itself a valid envelope**:

```json
{
  "event_type": "booking.requested.dlq",
  "trace_id": "<original trace_id, or trace-unknown-<uuid> if the original was unparseable>",
  "timestamp": "2026-11-16T18:30:14.002Z",
  "actor_id": "svc-booking-worker",
  "entity": { "entity_type": "dead_letter", "entity_id": "booking.requested-1-482" },
  "payload": {
    "source_topic": "booking.requested", "source_partition": 1, "source_offset": 482,
    "consumer_group": "booking-worker", "attempts": 3,
    "failure_class": "PERMANENT|TRANSIENT_EXHAUSTED",
    "failure_reason": "payload.check_out must be after payload.check_in",
    "original_message": "<raw string exactly as received>"
  },
  "idempotency_key": "dlq-booking.requested-1-482"
}
```

Count of DLQ messages and of "rejected envelopes" (`failure_reason` starting with `ENVELOPE_`) are reported on the Platform dashboard and in the performance report (R-6.16).

---

## 7. Trace propagation

1. REST entry points accept optional header `X-Trace-Id`; otherwise generate `trace-<uuid4>`. It is returned in every response body/header.
2. The first event copies it into the envelope; every consumer reuses the **incoming** `trace_id` for everything it emits (never regenerates).
3. For AI, `trace_id` ↔ `task_id` 1:1; the harness stores `plan_id` against the `trace_id`; human approval events carry the same `trace_id`.
4. Every service writes `step_log` entries `{trace_id, event_type, service, timestamp, latency_ms, status, error}`; the dashboard can filter everything by `trace_id` (R-8.7).

---

## 8. Consumer groups (summary)

| Group | Subscribes to | Instances | Notes |
|---|---|---|---|
| `booking-worker` | `booking.requested` | 1…N | Scaling experiment: 1 vs 3 |
| `user-counter` | `property.saved`, `booking.approved`, `booking.cancelled` | 1 | Updates guest counters |
| `property-cache-invalidator` | `property.updated`, `availability.updated` | 1 | Redis namespace bump (safety net) |
| `property-rating-updater` | `review.created` | 1 | Recomputes rating/review_count |
| `review-reservation-facts` | `booking.approved`, `booking.cancelled` | 1 | Local replica for review validation |
| `waitlist-worker` (E1) | `booking.cancelled`, `availability.updated`, `waitlist.expired` | 1 | Durable offer state in MySQL |
| `booking-ai-approvals` | `ai.results` | 1 | Maintains `ai_approvals` table for booking guard |
| `analytics-logger` | all topics incl. `.dlq` (regex) | 1 | Writes `event_log` |
| `realtime-gw-<uuid>` | booking.*, availability/property.updated, message.sent, waitlist.offered | per instance (broadcast) | |
| `agent-parser`, `agent-chair`, `agent-matcher`, `agent-risk`, `agent-value`, `agent-auditor`, `agent-explainer` | per 2.2 | 1 each | Each its own group ⇒ each sees every message of its topics |
| `ai-recorder` | all AI topics | 1 | Only writer of `debate_messages` |
| `ai-ws-<uuid>` | all AI topics | per ai-api instance | Live fan-out to WebSocket |

---

## 9. Failure-handling contract (what every consumer must do)

1. `poll` → 2. parse JSON (fail ⇒ DLQ `ENVELOPE_NOT_JSON`) → 3. validate envelope + `event_type`/topic rule + payload schema (fail ⇒ DLQ `ENVELOPE_*`/`PAYLOAD_*`) → 4. dedupe via idempotency store (hit ⇒ commit offset, log `DUPLICATE_SKIPPED`) → 5. handle with bounded retry for transient errors → 6. on success: business write + idempotency row in **one transaction** → 7. publish outcome events via outbox → 8. commit offset. Crash at any point leaves the system re-processable; see ADR-004 for the crash-point analysis.

## 10. Negative tests required (R-6.17, R-10.7)

`shared/event-contracts/tests/` and `tests/failure-recovery/` must include at least: not-JSON; missing `trace_id`; extra envelope field; bad timestamp (no `Z`); `event_type` not matching topic; payload missing required field; duplicate message (same idempotency_key twice); poison message exhausting retries; unknown event type. Each must produce a DLQ record or a `DUPLICATE_SKIPPED` log, and the test output is saved as evidence.

## 11. Sample records (for the contract tests)

See `shared/event-contracts/samples/` (to be created in S0): one valid sample per event type and one invalid sample per negative case above.
