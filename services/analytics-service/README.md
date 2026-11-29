# Account analytics

`GET /analytics/guest/dashboard?guest_id=...&days=30` and
`GET /analytics/host/dashboard?host_id=...&days=30` require the matching account's
guest or host JWT. A different ID or role returns `403 NOT_OWNER` before any
snapshot or event-log read. `days` accepts 1–90 and defaults to 30.

The window contains exactly that many UTC calendar dates, including today,
through the request's captured time. Daily series include every date. Future
reservations and events are excluded; absent averages and undefined ratios are
`null`, while zero counts mean zero recorded observations.

## Data and availability

Current bookings come from fully paginated `/bookings/byGuest` or
`/bookings/byProperty` responses. Current host inventory comes from the owner's
paginated `/properties/search`, including draft and inactive listings and
excluding deleted listings. The verified caller JWT and trace ID are forwarded;
analytics never queries another service's database. Configure
`BOOKING_BASE_URL` (default `http://127.0.0.1:8003`) and `PROPERTY_BASE_URL`
(default `http://127.0.0.1:8002`).

The complete dashboard read, including all snapshot services/pages, event-log
queries and aggregation, has a three-second deadline. Missing services, incomplete or changing pagination,
duplicate page identities, wrong-owner rows, and unusable snapshot fields return
`503 DEPENDENCY_UNAVAILABLE`. Guest booking reads may also depend on review-service.
Snapshots across pages/services are not atomic; detectable inconsistencies fail
instead of returning partial totals.

Historical observations use only analytics-owned `event_log`. Canonical
topic/type pairs and shared payload schemas are checked again, dead letters and
malformed records are excluded, and natural event identities suppress replay.
Save/unsave changes use their event keys, preserving save → unsave → save.
Old task requests/opinions and first messages remain available as relationship
anchors even when the corresponding result or response falls inside the window.

## Guest metrics

- Bookings by day: unique recorded reservations by their UTC creation date,
  including all resulting statuses. Still-processing requests have no row yet.
- Status summary: current statuses across the complete guest reservation
  history, including expired reservations.
- Saved activity: observed save and unsave changes during the window, rather
  than the current saved-list size.
- Match score: mean observed matcher score (0–1) for each property's final
  recommendation in the window, joined to the owning guest's task. This is
  distinct from final confidence. Missing scores contribute no observation.
- Recommendation decisions: unique in-window approval IDs belonging to the
  deciding guest, checked against task ownership when a request is recorded.

## Host metrics

- Funnel: observed property views, saves, booking requests and approvals during
  the window for current inventory. Conversion values are activity-count ratios,
  not cohort probabilities; an approval can concern an older request, and ratios
  can exceed one. A zero denominator produces `null`.
- Occupancy: unique currently confirmed property-nights on the selected dates
  divided by current non-deleted listing count × days. Draft/inactive listings
  remain in the denominator. Host-blocked dates are not subtracted.
- Nightly price: arithmetic mean of current listing prices, not booked ADR or a
  historical price average.
- Revenue: stored nightly rent on each overlapping currently confirmed stay
  night, using decimal arithmetic. Cancelled stays, cleaning/service fees,
  settlement, refunds and payouts are excluded. Instant bookings use their stored
  reservation price just like other confirmed bookings.
- Cancellations: current cancelled count and fraction in the reservation-creation
  cohort for the selected window; the date of cancellation is not inferred.
- Ratings: daily mean of observed new review ratings; days without reviews are
  `null`, never zero stars.
- Response time: mean and median minutes from a booking request or the first
  guest message in a thread to the first human host decision/reply. The first
  response must occur in the window; its start may be older. Host approvals,
  explicit declines and host cancellations count; instant booking, automatic
  conflict declines and unanswered requests do not. Earlier host-initiated
  messages are not replies. Account message threads without a property are
  included; property-linked threads are limited to current inventory.

Event history has no completeness watermark. Zero observations do not prove
there was no activity before the logger/producers were running. The existing
APIs cannot reconstruct deleted-property host history, historical sellable
inventory, or payment-settled revenue. Matcher scores may be absent until the
matcher producer is running.

## Verification

From the repository root, run `python -m pytest services/analytics-service/tests`
and `python -m ruff check services/analytics-service` with the project's Python
environment. Account dashboard Mongo tests use unique temporary databases and
drop only those owned databases. Set `MONGO_URL` to a running local Mongo server
to exercise real persistence; those checks otherwise report a skip.
