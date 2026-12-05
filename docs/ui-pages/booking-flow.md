# Booking flow and reservation status — page brief

Story US-45 (guest booking flow) · Requirements: UI-05 (as listed for US-45 in `docs/user-stories.md`), BR-04 · Calls `/properties/get`, `/bookings/request`, `/bookings/get`.

**Provenance:** the author of the US-45 pull request kept this brief outside Git. This copy was written from the merged code on 2026-11-27 so the team can check it (ui-spec 10). It describes what the code does; the author should correct anything that is wrong.

## 1 Purpose
Let a signed-in guest ask for a stay in three steps (review trip, message the host, confirm), then follow the request to its outcome on a status page. The guest never sees a raw status code; each status has a pill, a heading and a sentence.

## 2 Routes
* `/book/:propertyId?check_in=&check_out=&guests=` — the three steps. Guests only (`ProtectedRoute` + `RoleGuard`).
* `/trips/:reservationId` — status page (the ui-spec calls it `/trips/:id`). Same guards.

## 3 Project-specific requirements
* The request sends `property_id`, `check_in`, `check_out`, `guest_count`, optional `guest_message` (up to 1,000 characters) and an `Idempotency-Key` (a UUID).
* **Retry safety.** The attempt (key + exact request) is saved in `sessionStorage` before it is sent. After a lost response, a timeout or a refresh, "Retry request" sends the SAME key and body; the API replays an accepted request instead of creating a second one.
* **Refused retry.** The API replays an accepted request before it validates the dates, so a 400 or 422 means that key was never accepted. The saved attempt is cleared and the guest is returned to step 1 with the message, to fix the dates.
* Client checks mirror the server: both dates valid, check-in not in the past (the guest's local date), 1 to 30 nights, guests between 1 and min(capacity, 16).
* The price beside the form is an estimate (BR-04: nightly x nights, cleaning fee, 10% service fee, in cents). The status page shows the worker's saved price only when every part of it is a number; a rejected request has none.
* **Wording by listing type.** Step 3 says the stay confirms right away when the listing has `instant_book`, otherwise that it is confirmed only after the host approves. On the status page a CONFIRMED reservation whose history shows `CONFIRMED` with reason `INSTANT_BOOK` says no host approval was needed; any other CONFIRMED says the host approved.
* Rejection reasons come from the status history and are worded by `rejectionMessage`.

## 4 Component hierarchy
```
BookingPage:      section > nav(3-step progress, aria-current) + h1 + listing summary + [step form] + PriceSummary
  step 1:         form(TextField check-in, TextField check-out, TextField guests, Continue)
  step 2:         form(textarea message + counter, Back, Continue)
  step 3:         dl(dates, guests, message) + wording note + [saved-attempt note] + [ErrorState] + Back + Request/Retry
BookingStatusPage: section > aria-live region(StatusPill + h1 + reason + sentence) + [ErrorState] + trip dl + [PriceBreakdown] + reference + trace ID link + Refresh / Plan another stay / Explore stays
```

## 5 Responsive behaviour
* < lg: one column, the price summary under the form. >= lg: form and a 22 rem price column. The progress bar keeps three columns and stacks icon over label on narrow screens.
* Checked at 1280 px and 390 px (screenshots under `docs/evidence/S6/us45/`): no horizontal overflow.

* **Trace ID (2026-12-04).** Under the reservation reference the status page shows the reservation's `trace_id` (returned by `/bookings/get`) as a link to `/ops/trace/<id>`, so a guest or the team can follow this booking in the trace explorer. No line is shown when the field is missing.

## 6 States
* Loading: skeleton and "Loading your stay…" while the listing loads. Listing not ACTIVE: "This stay is unavailable". Listing load failure: error with retry and trace id.
* Sending: the button shows "Sending request…" and is disabled; a second click is ignored.
* **Live (US-23).** The status page listens on the guest's own `user:<id>` channel of the realtime gateway. A `booking.status` push for this reservation makes it re-read `/bookings/get` at once (the push is a hint; what is shown is always what the server returns). The page also re-reads after a reconnect. Polling stays as the fallback if the socket is down: every 1 s while PROCESSING, every 5 s while PENDING, stopping at any final status. A 404 is retried for up to 30 s (the worker has not saved the row yet) before "We can't find this request yet".
* **Nights taken meanwhile (REQ-RT-01).** The booking page listens on the listing's `property:<id>` channel. When nights that overlap the chosen dates are reserved or blocked (`availability.changed`), an alert says "Some of these nights were just taken by someone else. Choose different dates, or request anyway and we will tell you right away." It follows the dates currently chosen, and clears when those nights are released or unblocked. Nights are half-open: a stay that starts the day this one ends does not conflict. The request itself is still judged by the worker (a taken night is rejected there).
* Error: server message with `trace_id`; the status page offers a read-only retry.

## 7 Accessibility notes
One `h1` per step, focused on every step change; progress marks the current step with `aria-current`; the status region is `aria-live="polite"`; errors use `role="alert"`; the done-step check has an accessible name. The component tests and the browser run include an axe scan with no violations.

## 8 Marketplace-style polish (UI only, 2026-11-29)
Presentation changes only: no change to the request, the idempotency key, the saved attempt, the retries, the live updates or the status page logic.
* **Progress:** the three steps are a segmented bar (a thick line in the accent colour for done and current steps, grey for the rest). Same list, same `aria-current`.
* **Price card:** rounded, raised (`shadow-md`), with a listing photo above "Price details" from `/properties/get` `images[0]` (a generated illustration when there is none). The photo is decorative (`alt=""`) and shows from `lg` up only; on a phone the card is the same collapsible "Price details".
* **Confirm step:** dates, guests and message sit in one bordered panel with dividers; the instant-book or host-approval note has an icon (decorative) and the same text; the "Request to book" button is large.
* **Checked:** `tsc --noEmit` clean; the full frontend suite passes (362 tests, none edited). A real Chrome run with a signed-in test guest (`docs/evidence/ui/booking-flow/`): steps 1 to 3 at 1280, 768 and 375 px, one real request and its status page at all three widths, a simulated 503 error state and the saved-request state after a reload. No horizontal overflow anywhere; axe finds nothing in `main` after one fix (the trace ID text in the error box was too light on its pale red tint: `ui/States.tsx`, now `text-ink-2`).
* **Not checked:** the live "nights just taken" alert in a browser, a screen reader, a touch device. On desktop width axe still reports the header search buttons (`label-content-name-mismatch`, US-42, every page); that is outside this page.
