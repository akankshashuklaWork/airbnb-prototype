# REST + WebSocket API Specification (Design Pack — Stage 7, Deliverable A)

**Status:** DRAFT v1 for team review · **Traces to:** R-2.A, R-6.1–6.7, R-7.25–7.26, R-10.1–10.2 · Endpoint names follow the professor's list **verbatim** (all `POST` unless marked `GET`). Endpoints we added are marked **[ours]**.
**OpenAPI:** every FastAPI service serves `/openapi.json` generated from its Pydantic models; `scripts/export_openapi.py` writes `docs/openapi/<service>.json`. A **route-conformance test** compares each service's routes with `shared/api-contract/endpoints.yaml` (a machine-readable copy of the tables below) so the code cannot drift from this document.

---

## 1. Conventions

| Item | Rule |
|---|---|
| Base URLs (dev) | user `:8001` · property `:8002` · booking `:8003` · messaging `:8004` · review `:8005` · analytics `:8006` · ai `:8007` · realtime-gateway `:8008` (WebSocket) |
| Body | `application/json`, UTF-8. Dates `YYYY-MM-DD` (stay end = check-out day, exclusive). Timestamps ISO-8601 UTC with `Z`. Money = JSON number, 2 decimals, USD |
| IDs | `<prefix>-<uuid4>` strings (see Kafka contracts 1.4) |
| Auth | `Authorization: Bearer <JWT>`; claims `sub` (e.g. `guest-…`), `role` ∈ `guest`,`host`,`service`, `exp` (60 min). Tokens come from `POST /auth/login`. Service-to-service calls use a `role=service` token |
| Headers | `X-Trace-Id` (optional in, always out); `Idempotency-Key` (required on `/bookings/request`, `/bookings/approve`, `/bookings/decline`, `/bookings/cancel`, `/ai/requests`; optional elsewhere) |
| Success | `{"data": …, "trace_id": "trace-…"}`; lists add `"page": {"page","page_size","total"}` |
| Error | `{"error": {"code": "DATES_UNAVAILABLE", "message": "…", "details": {…}, "trace_id": "trace-…"}}` |
| Pagination | `page` (default 1), `page_size` (default 20, max 50) |
| Idempotent replay | Same `Idempotency-Key` + same body ⇒ original status + body, header `Idempotent-Replay: true`. Same key + different body ⇒ `409 IDEMPOTENCY_KEY_REUSED` |
| Health | every service: `GET /health` (process up), `GET /ready` (dependencies reachable; 503 if not) |

### 1.1 Status codes and error codes (R-10.1)

| HTTP | `error.code` | When |
|---|---|---|
| 400 | `MALFORMED_JSON` | Body is not valid JSON |
| 401 | `UNAUTHENTICATED` / `TOKEN_EXPIRED` | Missing/invalid/expired token |
| 403 | `FORBIDDEN` / `NOT_OWNER` / `NOT_A_PARTICIPANT` | Authenticated but not allowed (R-10.1 "unauthorized actions") |
| 404 | `GUEST_NOT_FOUND`, `HOST_NOT_FOUND`, `PROPERTY_NOT_FOUND`, `RESERVATION_NOT_FOUND`, `THREAD_NOT_FOUND`, `REVIEW_NOT_FOUND`, `TASK_NOT_FOUND`, `WAITLIST_NOT_FOUND` | Unknown ID |
| 409 | `DUPLICATE_EMAIL`, `DATES_UNAVAILABLE`, `STALE_VERSION`, `STALE_AVAILABILITY`, `INVALID_STATE_TRANSITION`, `ALREADY_REVIEWED`, `ALREADY_RESPONDED`, `ALREADY_ON_WAITLIST`, `IDEMPOTENCY_KEY_REUSED`, `RESULT_NOT_READY` | State/uniqueness/conflict |
| 422 | `VALIDATION_ERROR`, `CANCELLATION_WINDOW_CLOSED`, `STAY_NOT_COMPLETED`, `REASON_REQUIRED` | Valid JSON but breaks a rule; `details.fields` lists each field error |
| 500 | `INTERNAL_ERROR` | Unexpected bug (never leaks stack trace) |
| 503 | `EVENT_BUS_UNAVAILABLE`, `DATABASE_UNAVAILABLE`, `DEPENDENCY_UNAVAILABLE` | Kafka/MySQL/Mongo or an upstream service is down — **no state changed; safe to retry with the same Idempotency-Key** |
| 504 | `DEPENDENCY_TIMEOUT` | Upstream call timed out |

### 1.2 Common validation (applies to all services; Pydantic models in `shared/api-contract`)

`email` RFC-style, ≤255 · names 1–80 chars · `phone` 7–20 chars of digits/`+ -()` · `nightly_price` 1.00–10000.00 · `cleaning_fee` 0–2000 · `capacity` 1–16 · `bedrooms` 0–20 · `bathrooms` 0–20 (0.5 steps) · stay length 1–30 nights · `check_in` ≥ today · `rating` int 1–5 · text fields trimmed and length-capped · unknown fields rejected (`extra="forbid"`).

---

## 2. User Service (`:8001`) — owner M1 · MySQL `user_db`

| Endpoint | Auth | Request body | Success | Errors |
|---|---|---|---|---|
| `POST /auth/login` **[ours]** | public | `email*`, `password*`, `role*` (`guest`/`host`) | 200 `{token, expires_in, user:{id, role}}` | 401 `UNAUTHENTICATED` |
| `POST /guests/create` | public | `first_name*`, `last_name*`, `email*`, `password*` (≥8), `phone?`, `location?`, `profile_photo_url?`, `preferences?` (object) | 201 guest (all 4 attributes, never the password) | 409 `DUPLICATE_EMAIL`, 422 |
| `POST /guests/get` | guest (self) · host (public fields only) | `guest_id*` | 200 guest | 403, 404 `GUEST_NOT_FOUND` |
| `POST /guests/update` | guest (self) | `guest_id*` + any of `first_name,last_name,phone,location,profile_photo_url,preferences` | 200 guest | 403 `NOT_OWNER`, 404, 422 |
| `POST /guests/delete` | guest (self) | `guest_id*` | 200 `{deleted:true}` (soft delete) | 403, 404 |
| `POST /guests/search` | host | `q?` (name/email prefix), `location?`, `page?`, `page_size?` | 200 list of guest summaries | 403, 422 |
| `POST /hosts/create` | public | `name*`, `email*`, `password*`, `phone?`, `profile_photo_url?` | 201 host | 409 `DUPLICATE_EMAIL`, 422 |
| `POST /hosts/get` | any authenticated | `host_id*` | 200 host (`response_rate`, `response_time`, `verification_status`, `host_since`, `access_level`) | 404 `HOST_NOT_FOUND` |
| `POST /hosts/update` | host (self) | `host_id*` + any of `name,phone,profile_photo_url` | 200 host | 403, 404, 422 |

`response_rate`, `response_time`, `verification_status`, `access_level` and the two counters are **system-maintained** — a client sending them gets 422.

Example — `POST /guests/create` → `201`:
```json
{"data":{"guest_id":"guest-3a7b9c10-…","first_name":"Asha","last_name":"Rao","email":"asha@example.test","phone":"+14085550100","location":"San Jose, CA","profile_photo_url":null,"preferences":{"amenities":["kitchen","parking"]},"saved_properties_count":0,"booking_count":0,"profile_created_datetime":"2026-11-16T18:00:00Z"},"trace_id":"trace-…"}
```

---

## 3. Property Service (`:8002`) — owner M2 · MySQL `property_db` + Redis

| Endpoint | Auth | Request body | Success | Errors |
|---|---|---|---|---|
| `POST /properties/create` | host | `title*`, `description*`, `property_type*`, `address_line*`, `city*`, `state*`, `country?`, `postal_code?`, `latitude?`, `longitude?`, `capacity*`, `bedrooms*`, `bathrooms*`, `nightly_price*`, `cleaning_fee?`, `amenities?` (array from vocabulary), `instant_book?` (VERIFIED hosts only), `images?` (array of `{url, alt_text}`, first = primary; ≥ 3 recommended for the gallery), `status?` | 201 property | 403, 422 (`details.fields`) |
| `POST /properties/get` | public | `property_id*` | 200 property incl. `amenities[]`, `images[]`, `rating`, `review_count`, `availability_version`, `row_version` | 404 |
| `POST /properties/update` | host (owner) | `property_id*`, `expected_row_version?`, any updatable listing field, `amenities?` | 200 property; emits `property.updated`; **invalidates search cache** | 403 `NOT_OWNER`, 404, 409 `STALE_VERSION`, 422 |
| `POST /properties/delete` | host (owner) | `property_id*` | 200 `{status:"DELETED"}` (soft; new bookings rejected) | 403, 404 |
| `POST /properties/search` | public | `city?`, `check_in?`+`check_out?` (both or neither), `min_price?`, `max_price?`, `property_type?`, `guests?`, `amenities?` (array, all required), `min_rating?`, `host_id?` (own listings; host token), `sort?` (`rating_desc` default, `price_asc`, `price_desc`), `page?`, `page_size?` | 200 list + `meta:{cache:"HIT"\|"MISS"\|"BYPASS", took_ms, strategy:"mysql_indexed"\|"cached"\|"mysql_no_index"}` (also header `X-Cache`; `mysql_no_index` only on a benchmark instance started with `SEARCH_IGNORE_INDEXES=1`, US-16) | 422 |
| `POST /properties/save` | guest | `property_id*`, `action?` (`save` default / `unsave`) | 200 `{saved:true\|false}`; emits `property.saved` | 404, 403 |
| `POST /properties/saved` **[ours]** | guest | `page?`,`page_size?` | 200 list of saved properties | — |
| `POST /properties/facets` **[ours]** | public | `city?` | 200 `{cities:[{city,state,count}], property_types:[{type,count}], amenities:[…vocabulary…], price:{min,max}, capacity:{max}}` — powers the search suggestions, price-slider bounds and amenity checklist (UI filters never hard-code lists) | — |
| `POST /properties/availability` | `QUERY` public; `BLOCK`/`UNBLOCK` host owner; `RESERVE`/`RELEASE` **service only** | `action*` ∈ `QUERY`,`BLOCK`,`UNBLOCK`,`RESERVE`,`RELEASE`; `property_id*`; `start_date`,`end_date` (required except `UNBLOCK`/`RELEASE`); `availability_id` (`UNBLOCK`); `reservation_id` (`RESERVE`/`RELEASE`); `expected_version?` | `QUERY` 200 `{availability_version, blocked:[…], reserved:[…], is_available?, conflicting_nights?}` · `BLOCK` 201 `{availability_id, availability_version}` · `UNBLOCK` 200 · `RESERVE` 200 `{reserved:true, availability_id, already_reserved}` · `RELEASE` 200 `{released:true}` (idempotent) | 403, 404, 409 `DATES_UNAVAILABLE` (`details.conflicting_nights`), 409 `STALE_AVAILABILITY` (`details.current_version`), 422 |

Search response row: `{property_id, title, property_type, city, state, nightly_price, cleaning_fee, capacity, bedrooms, bathrooms, rating, review_count, amenities[], images[] (up to 5, for the card carousel), available_for_dates? ({check_in, check_out} echoed when dates were searched), saved? (bool, when a guest token is sent)}`.

Example — `RESERVE` conflict → `409`:
```json
{"error":{"code":"DATES_UNAVAILABLE","message":"2 of the requested nights are already taken","details":{"conflicting_nights":["2026-12-02","2026-12-03"]},"trace_id":"trace-…"}}
```

---

## 4. Booking Service (`:8003` API; separate `booking-worker` and `waitlist-worker` processes) — owner M3 (waitlist: M1) · MySQL `booking_db`

| Endpoint | Auth | Request body | Success | Errors |
|---|---|---|---|---|
| `POST /bookings/request` | guest · **`Idempotency-Key` required** | `property_id*`, `check_in*`, `check_out*`, `guest_count*`, `guest_message?`, `ai_task_id?` | **202** `{reservation_id, status:"PROCESSING", idempotency_key}` — API only validates the shape, publishes `booking.requested` and returns; the **worker** creates the row | 422 `VALIDATION_ERROR`, 409 `IDEMPOTENCY_KEY_REUSED`, 503 `EVENT_BUS_UNAVAILABLE` |
| `POST /bookings/get` | guest (own) · host (own property) | `reservation_id*` | 200 reservation (all 4 attributes) + `history[]` (status transitions) | 403, 404 `RESERVATION_NOT_FOUND` (also returned during the brief window before the worker commits — client waits for the WebSocket `booking.status` event or polls) |
| `POST /bookings/byProperty` | host (owner) | `property_id*`, `status?` (array), `from?`, `to?`, `page?` | 200 list | 403, 404 |
| `POST /bookings/byHost` **[ours]** | host (self) | `host_id*`, `status?` (array), `page?`, `page_size?` | 200 list across all of the host's listings, oldest request first (`booking_datetime`); used for the host's "Requests waiting for you" list | 403 `NOT_OWNER` (not that host, or not a host) |
| `POST /bookings/byGuest` | guest (self) | `guest_id*`, `status?` (array), `upcoming?` (bool), `page?` | 200 list (booking history, upcoming, cancellations; each item has `review_prompt:true` when completed and not yet reviewed) | 403 |
| `POST /bookings/approve` | host (owner) · `Idempotency-Key` required | `reservation_id*`, `expected_row_version?` | 200 reservation `CONFIRMED`; emits `booking.approved`; auto-declines overlapping `PENDING` reservations | 403, 404, 409 `INVALID_STATE_TRANSITION`, 409 `DATES_UNAVAILABLE` (reservation becomes `DECLINED`), 409 `STALE_VERSION`, 503 `DEPENDENCY_UNAVAILABLE` (property-service down; state unchanged) |
| `POST /bookings/decline` | host (owner) · `Idempotency-Key` required | `reservation_id*`, `reason?` | 200 reservation `DECLINED`; emits `booking.declined` | 403, 404, 409 `INVALID_STATE_TRANSITION` |
| `POST /bookings/cancel` | guest (own) or host (owner) · `Idempotency-Key` required | `reservation_id*`, `reason?` (**required if host**) | 200 reservation `CANCELLED`; releases nights if it was `CONFIRMED`; emits `booking.cancelled` | 403, 404, 409 `INVALID_STATE_TRANSITION`, 422 `CANCELLATION_WINDOW_CLOSED` (guest < 48 h before check-in), 422 `REASON_REQUIRED` |
| `POST /waitlist/join` **[ours, E1]** | guest | `property_id*`, `check_in*`, `check_out*`, `guest_count*` | 201 `{waitlist_id, position, status:"WAITING"}` | 409 `ALREADY_ON_WAITLIST`; 422 `VALIDATION_ERROR` if dates are available or guest count exceeds capacity |
| `POST /waitlist/leave` **[ours, E1]** | guest | `waitlist_id*` | 200; an active offer hold is released and the next eligible waiter is considered | 404, 409 `INVALID_STATE_TRANSITION` after acceptance |
| `POST /waitlist/byGuest` **[ours, E1]** | guest | `page?`, `page_size?` | 200 `{entries:[...], page, page_size, total}` | 422 |
| `POST /waitlist/accept` **[ours, E1]** | guest · `Idempotency-Key` required | `waitlist_id*` | 202 `{reservation_id, status:"PROCESSING"}`; creates a normal booking request with saved guest count and the existing 15-minute hold | 409 `INVALID_STATE_TRANSITION` if expired or already accepted with a different key |

**Booking request lifecycle the client sees:** `202 PROCESSING` → WebSocket `booking.status` with `PENDING` (or `CONFIRMED` for instant-book, or `REJECTED` with `reason_code`) → later `CONFIRMED`/`DECLINED`/`CANCELLED`.

Example — request:
```http
POST /bookings/request
Authorization: Bearer …
Idempotency-Key: 7d9e6c1e-2f3a-4c55-8d90-0a1b2c3d4e5f
{"property_id":"property-0001","check_in":"2026-12-02","check_out":"2026-12-04","guest_count":2,"guest_message":"Arriving late"}
```
```json
{"data":{"reservation_id":"reservation-52c1d0aa-…","status":"PROCESSING","idempotency_key":"booking-request-7d9e6c1e-…"},"trace_id":"trace-8f1c…"}
```

---

## 5. Messaging Service (`:8004`) — owner M1 · MongoDB

| Endpoint | Auth | Request body | Success | Errors |
|---|---|---|---|---|
| `POST /threads/open` | guest or host | `participant_id*` (the other party), `property_id?`, `reservation_id?` | 200/201 thread (idempotent: returns the existing thread for the same pair + property) | 404, 403 (guest↔guest not allowed), 422 |
| `POST /threads/get` | participant | `thread_id*` | 200 thread `{thread_id, participants[], property_id?, last_message, unread_count}` | 403 `NOT_A_PARTICIPANT`, 404 |
| `POST /messages/list` | participant | `thread_id*`, `before?` (timestamp), `limit?` (≤50) | 200 messages oldest→newest; receiver's messages become `READ` | 403, 404 |
| `POST /messages/send` | participant | `thread_id*`, `message_text*` (1–4000), `client_message_id?` (dedupe) | 201 message `{message_id, thread_id, sender_id, receiver_id, timestamp, message_text, delivery_status}`; emits `message.sent` | 403, 404, 422 |
| `POST /threads/byUser` | self | `user_id*`, `page?` | 200 threads, newest first | 403 |

---

## 6. Review Service (`:8005`) — owner M1 · MongoDB

| Endpoint | Auth | Request body | Success | Errors |
|---|---|---|---|---|
| `POST /reviews/create` | guest | `reservation_id*`, `rating*` (1–5), `review_text*`, `categories?` (object of 1–5 scores) | 201 review; emits `review.created` | 403 `NOT_OWNER` (not your reservation), 404 `RESERVATION_NOT_FOUND`, 409 `ALREADY_REVIEWED`, 422 `STAY_NOT_COMPLETED` (check-out must be ≤ today and reservation `CONFIRMED`) |
| `POST /reviews/get` | public | `review_id*` | 200 review | 404 |
| `POST /reviews/byProperty` | public | `property_id*`, `min_rating?`, `page?` | 200 list + `summary:{count, average}` | 404 |
| `POST /reviews/respond` | host (owner of reviewed property) | `review_id*`, `response_text*` | 200 review with `response_text`; emits `review.responded` | 403, 404, 409 `ALREADY_RESPONDED` |

---

## 7. Analytics and Logging Service (`:8006`) — owner M1 (ingest, trace) + panel owners · MongoDB

| Endpoint | Auth | Input | Success |
|---|---|---|---|
| `POST /events/ingest` | optional token | **Client mode:** `event_type*` (whitelist: `property.viewed`), `payload*`, `session_id*` — the service builds the envelope (actor from token or `guest-anonymous`, new `trace_id`, idempotency key from session+property+minute) and publishes. **Envelope mode (tests):** `{"envelope": {…}}` — validated against the shared schema; invalid ⇒ **422** + counted as a rejected envelope (never published) | 202 `{published:true, topic, trace_id}`; 422 `ENVELOPE_INVALID` `details.errors[]` |
| `GET /analytics/properties/top` | any signed-in user | `metric*` (`views`/`bookings`/`revenue`), `city?` (case-insensitive), `days?` (1 to 90, default 30), `limit?` (1 to 50, default 10) | 200 `[{property_id, title, value}]`, highest value first, ties by `property_id`. `views` counts `property.viewed`; `bookings` and `revenue` use `booking.approved` in the window minus reservations later cancelled from `CONFIRMED` (`revenue` sums their `total`). `title` comes from `/properties/get` and is null for a deleted listing. 401, 422, 503 `DATABASE_UNAVAILABLE` / `DEPENDENCY_UNAVAILABLE` |
| `GET /analytics/funnel` | any signed-in user | `host_id?`, `property_id?` (both narrow the scope), `days?` (1 to 90, default 30) | 200 `{views, saves, requests, approved, conversion:{view_to_request, request_to_approved}}`: the same event definitions as the host dashboard funnel; a conversion is null when its base is 0. 401, 422, 503 `DATABASE_UNAVAILABLE` |
| `GET /analytics/geo` | any signed-in user | `metric*` (`views`/`bookings`), `days?` (1 to 90, default 30) | 200 `[{city, state, lat, lng, value}]`, one row per city and state, highest value first; `state`, `lat`, `lng` come from `/properties/get` (`lat`/`lng` are the mean of the listings that have coordinates, else null); `bookings` counts standing bookings as above. 401, 422, 503 |
| `GET /analytics/host/dashboard` | host (self) | `host_id*`, `days?` (default 30) | 200 `{funnel, occupancy_rate, avg_nightly_price, revenue_trend:[{date,amount}], cancellations:{count,rate}, rating_trend:[{date,avg}], response_time:{avg_minutes, p50_minutes}}` |
| `GET /analytics/guest/dashboard` | guest (self) | `guest_id*`, `days?` | 200 `{bookings_by_day:[{date,count}], reservation_status_summary:{PENDING,CONFIRMED,…}, saved_activity:[{date,saved,unsaved}], avg_match_score, recommendation_approvals:{APPROVED_AS_IS,EDITED,REJECTED}}` |
| `GET /analytics/platform` **[ours]** | any | `minutes?` (default 60) | 200 `{events_by_topic, throughput_per_min:[…], consumer_lag:[{group,topic,lag}], retry_count, dlq_count, rejected_envelopes, avg_workflow_latency_ms}` |
| `GET /analytics/ai` **[ours]** | any | `days?` | 200 `{agent_timeline, disagreement_size, challenge_count, votes:{KEEP,SWITCH,ABSTAIN}, dissent_rate, precision_at_10, recall_at_10, approval_categories}` (precision/recall read from the latest stored `eval_runs`) |
| `GET /analytics/trace/{trace_id}` **[ours]** | any | — | 200 merged timeline of `event_log` + `step_log` (+ debate messages) for one `trace_id` (R-8.7) |

---

## 8. AI Agent Service (`:8007`, FastAPI) — owners M4 (agents/debate) + M5 (harness/approval) · MongoDB + Kafka

| Endpoint | Auth | Request | Success | Errors |
|---|---|---|---|---|
| `POST /ai/requests` | guest · `Idempotency-Key` required | `request_text*` (10–1000 chars), `max_results?` (≤10), `disable_auditor?` (benchmark only), `inject_fault?` (only if `AI_FAULT_INJECTION=1`) | **202** `{task_id, trace_id, state:"WAITING", stream_url:"/ai/tasks/{task_id}/stream"}`; publishes `ai.requests.created` | 422, 503 `EVENT_BUS_UNAVAILABLE` |
| `GET /ai/tasks/{task_id}` | guest (owner) | — | 200 `{task_id, trace_id, state, state_history[], requirements? (parsed — rendered as chips), warnings[] (plain-language notes from the parser, for example "Please include a destination city."; `[]` when none), plan:{plan_id, steps:[{step_id,name,agent,input_ref,expected_output,status}]}, agents:{parser:{…}, matcher:{status,published_at,top1?,confidence?}, risk:…, value:…, auditor:…, chair:…, explainer:{status,published_at?,method?}}, round, challenges_count, votes_count, missing_agents[], result_available}` where every agent `status` ∈ **`WAITING`, `PROCESSING`, `COMPLETED`, `TIMED_OUT`, `FAILED`** | 403, 404 `TASK_NOT_FOUND` |
| `GET /ai/results/{task_id}` | guest (owner) | — | 200 `{final, explanation, approval?}` (shapes = `ai.results.*` payloads) | 404, 409 `RESULT_NOT_READY` |
| `GET /ai/tasks/{task_id}/messages` **[ours]** | guest (owner) | `round?` | 200 ordered debate messages (for replay / trace view) | 404 |
| `POST /ai/tasks/{task_id}/approve` **[ours]** (assumption G2) | guest (owner) · `Idempotency-Key` required | `edited_text?`, `note?` (the guest's **reason for the edit**; shown in the approval record and used as feedback) | 200 `{approval_id, decision:"APPROVED_AS_IS"\|"EDITED"}`; publishes `ai.results.approval`; state → `COMPLETED` | 409 `INVALID_STATE_TRANSITION` (not `AWAITING_APPROVAL`), 404 |
| `POST /ai/tasks/{task_id}/reject` **[ours]** | guest (owner) · `Idempotency-Key` required | `reason_category*` ∈ `WRONG_PROPERTY`,`MISSED_CONSTRAINT`,`SAFETY_CONCERN`,`BAD_EXPLANATION`,`OTHER`; `reason?` | 200 `{approval_id, decision:"REJECTED"}` | 409, 404 |
| `POST /ai/tasks/{task_id}/feedback` **[ours]** | guest (owner) | `label*` (`HELPFUL`/`INCORRECT`), `note?` | 200; stores `trace_id`, recommendation, decision, and reason | 404, 409 `RESULT_NOT_READY` |
| `GET /ai/tasks/{task_id}/why-not/{property_id}` **[ours, E2]** | guest (owner) | none | 200 `{property_id, status, rank, recommended_property_id, factor_deltas:[{agent, factor, this, winner, delta, consolidated_delta}], agent_scores[], scores{this, winner, gap}, flipping_change:{factor, needed_change, from, to, new_rank}, flipping_changes[], changes_tested[], constraints[], availability{recorded, checked, available}, recomputed{matches_stored}, measured_evidence[], explanation_text}`. `status` is one of `RECOMMENDED`, `OUTSCORED`, `DECIDED_BY_RULE` (top combined score but the vote or written rule chose another), `FILTERED_OUT` (in the pool but outside the request), `NOT_AVAILABLE` (failed the availability re-check recorded in `decision_inputs`), `NO_RECOMMENDATION`, `EXCLUDED_BY_SEARCH` and `NOT_IN_CANDIDATES` (not in the pool: the listing is read from property-service and its dates queried). Scores come from the stored round-0 opinions; each change (lower price, add a requested amenity, clear a flagged risk signal) is tested by re-running the matcher, value and risk scoring, and `explanation_text` is a fixed template filled only with those numbers | 401, 403 `NOT_OWNER`, 404 `TASK_NOT_FOUND` / `PROPERTY_NOT_FOUND`, 409 `RESULT_NOT_READY`, 422, 503 `DATABASE_UNAVAILABLE` / `DEPENDENCY_UNAVAILABLE` |
| `GET /ai/versions`, `POST /ai/versions/{version_id}/promote`, `POST /ai/versions/{version_id}/rollback` **[ours]** | `X-Reviewer-Token` configured by `AI_REVIEWER_TOKEN` | no request body | 200 version registry / new active version (promotion is manual; rollback targets the active version and restores its previous version) | 403, 404, 409, 503 |
| `WS /ai/tasks/{task_id}/stream?token=…` | guest (owner) | — | see 9.2 | close 4401 (auth), 4404 (unknown task) |

A booking created from a recommendation must send `ai_task_id`; the booking worker rejects it (`INVALID_AI_APPROVAL`) unless `ai_approvals` has an `APPROVED_AS_IS`/`EDITED` row for that task — this is the human-approval guard (R-7.36).

---

## 9. WebSockets

### 9.1 Realtime Gateway — `WS :8008/ws?token=…` (owner M3)

Client → server: `{"action":"subscribe","channel":"user:<id>"}` (own id only) · `{"action":"subscribe","channel":"property:<id>"}` · `{"action":"unsubscribe","channel":"…"}` · `{"action":"ping"}` · **E3:** `{"action":"presence_join","property_id":"…"}` / `presence_leave` (heartbeat every 15 s).
Server → client (every push carries the originating event's timestamp so latency is measurable, R-13.4):

```json
{"type":"booking.status","channel":"user:guest-3a7b…","trace_id":"trace-8f1c…","event_type":"booking.pending","event_ts":"2026-11-16T18:30:12.9Z","server_ts":"2026-11-16T18:30:13.0Z","data":{"reservation_id":"reservation-52c1…","status":"PENDING"}}
{"type":"availability.changed","channel":"property:property-0001","event_ts":"…","server_ts":"…","data":{"start_date":"2026-12-02","end_date":"2026-12-04","action":"RESERVE"}}
{"type":"presence","channel":"property:property-0001","data":{"count":3}}
```
Types: `booking.status`, `availability.changed`, `property.changed`, `message.new`, `waitlist.offer`, `presence`, `pong`, `error`.

**What the gateway sends today (US-23, US-04).** Frames carry ids, statuses and codes only; text a person typed (a message, a decline reason, a cancellation reason) is read over REST.
* `booking.status` goes to the guest's and the host's `user:<id>` channels, one per booking event: `booking.pending` ⇒ `PENDING`, `booking.approved` ⇒ `CONFIRMED`, `booking.declined` ⇒ `DECLINED`, `booking.rejected` ⇒ `REJECTED` (guest only: the host never saw the request), `booking.cancelled` ⇒ `CANCELLED`. `data` is `{reservation_id, property_id, status}`, plus `reason_code` for `REJECTED` and `DECLINED`.
* `availability.changed` goes to every subscriber of `property:<property_id>`. `data` is `{start_date, end_date, action, availability_version}` (no reservation id).
* `message.new` goes to the receiver's `user:<id>` channel (ids only).
* Subscriptions: your own `user:<id>`, and any `property:<id>` (letters, digits, `_ . : -`, up to 128 characters), at most 20 property channels per connection. Anything else is answered with `{"type":"error"}`.
* Every frame has `event_ts` (the event's own timestamp) and `server_ts`, so delivery latency can be measured; clients treat a push as a hint and re-read the authoritative state over REST after a reconnect.

### 9.2 AI stream — `WS :8007/ai/tasks/{task_id}/stream?token=…`

On connect the service **replays** every stored message for the task (`"replay":true`) and then pushes live ones, so a browser refresh loses nothing. Messages arrive in `seq` order:

```json
{"seq":4,"replay":false,"type":"debate_message","trace_id":"trace-8f1c…","task_id":"task-5e…","topic":"debate.round.0","event_type":"debate.round.0.opinion","agent":"matcher","kafka_ts":"…","server_ts":"…","payload":{"top1":"property-0001","confidence":0.82,"ranking":[…]}}
{"seq":7,"type":"debate_message","event_type":"debate.round.1.challenge","agent":"chair","payload":{"to_agent":"auditor","question":"…"}}
{"seq":12,"type":"state_change","state":"AWAITING_APPROVAL"}
{"seq":13,"type":"final","payload":{…ai.results.final…}}
```
`type` ∈ `debate_message`, `state_change`, `final`, `explained`, `error`. Heartbeat `{"type":"ping"}` every 20 s.

---

## 10. Failure behaviour per service (R-3.2, R-10.1)

| Service | Kafka down | Own DB down | Redis down | Upstream service down |
|---|---|---|---|---|
| user | n/a (consumer lags, resumes) | 503 `DATABASE_UNAVAILABLE` | n/a | n/a |
| property | writes still succeed (outbox keeps events) | 503 | **search falls back to MySQL** (`meta.cache:"BYPASS"`), no error | n/a |
| booking API | `/bookings/request` ⇒ 503 `EVENT_BUS_UNAVAILABLE`; approve/decline/cancel still work (outbox) | 503 | n/a | approve ⇒ 503 `DEPENDENCY_UNAVAILABLE`, state unchanged |
| booking worker | stops consuming; resumes from committed offset | transient ⇒ retry ×3 ⇒ DLQ | n/a | transient ⇒ retry ×3 ⇒ DLQ (this is the **service-outage test**, R-10.7) |
| messaging / review | messaging still stores; event delayed via retry | 503 | n/a | review: reservation facts missing ⇒ 404 `RESERVATION_NOT_FOUND` |
| analytics | ingest ⇒ 503; queries still served from Mongo | queries ⇒ 503 | n/a | consumer-lag query degrades to `lag:null` |
| ai-api | `POST /ai/requests` ⇒ 503; GET/WS replay still served | 503 | n/a | agent missing ⇒ timeout handling (13.10), not an API error |
| realtime gateway | no pushes; clients reconnect and refetch state via REST | n/a | presence hidden | — |

## 11. Contract tests (R-10.7)

`tests/integration/test_api_contract.py`: for each endpoint — happy path, 401/403, 404, 422 (one bad field), and (where applicable) 409. `test_route_conformance.py`: routes in code == `endpoints.yaml`. Evidence saved to `docs/evidence/api/`.
