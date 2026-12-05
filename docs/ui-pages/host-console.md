# Host console: listings, reservations, availability calendar — page brief

Story US-47 (host listing cards, reservation list, month calendar) · Requirements: UI-06, HW-03 (as listed for US-47 in `docs/user-stories.md`) · Calls `/properties/search` (own listings), `/bookings/byHost`, `/bookings/byProperty`, `/bookings/approve|decline|cancel`, `/properties/availability` (QUERY, BLOCK, UNBLOCK).

**Provenance:** the author of the US-47 pull request kept this brief outside Git. This copy was written from the merged code on 2026-11-27 so the team can check it (ui-spec 10). It describes what the code does; the author should correct anything that is wrong. The calendar talks to property-service, not the booking API; its owner should review that part.

## 1 Purpose
Let a signed-in host see their own listings, open one, handle its reservation requests (approve, decline, cancel a confirmed stay) and block or unblock nights on a month calendar.

## 2 Routes
`/host` only (host role; `ProtectedRoute` + `RoleGuard`). The listing is chosen in-page, not in the URL. The ui-spec lists a separate `/host/reservations`; this page has "Reservations" and "Calendar" tabs inside one listing's workspace instead.

## 3 Project-specific requirements
* Listings come from `/properties/search` with the host's own `host_id` (6 per page, paged). Each card has a "Manage listing" button named after the listing.
* Reservations come from `/bookings/byProperty` with an optional `status[]` filter, `page` and `page_size` 10. The list shows dates, guest count, the saved total, the reservation id and a status pill.
* **Total.** Shown only when the saved price has a numeric `total`. A request the worker rejected is saved with an empty price (`{}`), so its row shows no total instead of "$NaN".
* **Trace ID (2026-12-04).** Each reservation row shows its `trace_id` as a link to `/ops/trace/<id>`.
* **Decisions.** Approve sends `expected_row_version` from the list row; decline and cancel send an optional / required `reason`. Cancel cannot be confirmed without a reason (the API also answers `REASON_REQUIRED`).
* **Retry safety.** Each decision gets an `Idempotency-Key`. The exact body and key are saved in `sessionStorage` before sending and reused after a timeout, a 5xx or a page reload ("Check ... result"). A definitive 4xx clears the record.
* **409 conflicts** (`DATES_UNAVAILABLE`, `STALE_VERSION`, `INVALID_STATE_TRANSITION`) show a toast and refresh the list.
* **Approve refused by a down dependency.** A 503 with code `DEPENDENCY_UNAVAILABLE` on approve means nothing was saved, so the panel says "Approval not completed ... nothing was changed. Try again in a moment." Any other failure whose outcome is unknown keeps the cautious "may already be complete" wording. Cancel is different on purpose: when property-service is down the cancellation IS recorded and repeating the same request finishes freeing the nights.
* **Listing form location (2026-12-04).** Street, city, state and postal code are shown; latitude and longitude sit in a closed "Exact map position (optional)" section, opened automatically when the listing already has coordinates or when they fail validation (so focus can reach the field). A city typed all in capitals or all in lower case is saved capitalised by property-service ("SAN JOSE" becomes "San Jose"); mixed case such as "McAllen" is kept as typed.
* **Calendar.** Month grid; drag with the mouse or choose a start and end with the keyboard. BLOCK sends `start_date`, an exclusive `end_date` and `expected_version`; UNBLOCK removes one chosen interval. Nights are shown as Available, Blocked or Reserved. There is no idempotency key for availability writes, so the calendar is re-queried after every outcome before another write is allowed.

## 4 Component hierarchy
```
HostConsole:        section > h1 + PendingRequests(section > h2 + count + ul(li: h3 listing name, dates, guests, total, Review request) + Pagination) + grid(article card: title, place, capacity, nightly price, Manage listing) + Pagination | EmptyState | QueryError
PropertyWorkspace:  section > Back("All listings") + h1 + nav(Reservations | Calendar, aria-current) + Reservations | AvailabilityCalendar
Reservations:       section > h2 + status select + [decision form] + ul(li: dates, guests, total, id, pill, guest message, actions) + Pagination
AvailabilityCalendar: month header (previous / next) + table "Nightly availability" of day buttons + selection summary + Block / Unblock buttons
```

## 5 Responsive behaviour
Listing cards: 1 column on phones, 2 from `sm`, 3 from `lg`. Reservation rows wrap their actions. Checked at 1440 px and 390 px width (screenshots under `docs/evidence/S5/us47/`): no horizontal overflow.

## 6 States
* Loading: "Loading your listings…", "Loading reservations…", "Loading availability…". Empty: "No listings to show", "No reservations to show". Error: the server message with `trace_id` and a retry.
* While a decision is open, the status filter, paging and other actions are disabled so the saved action cannot be changed under the host.
* Busy buttons show a spinner and ignore a second click.
* **Requests waiting for you (2026-12-04).** Above the listing filters, `/bookings/byHost` with `status: ["PENDING"]`, 5 a page, oldest request first, lists every pending request across the host's listings: listing name (looked up with `/properties/get`, the id while it loads), dates, guests, total and guest message. "Review request" opens that listing's workspace on the Reservations tab, where approve and decline keep their idempotency and recovery rules; returning to the list reloads it. Empty: "No requests are waiting...".
* **Live (US-23).** With a listing open, the page listens on the host's `user:<id>` channel and the listing's `property:<id>` channel. A `booking.status` push for this listing (a new request, a cancellation) or an `availability.changed` push reloads the reservation list and the calendar without a page refresh; the rows already on screen stay until the new answer arrives (no flash of "Loading…"), while a different filter or page never shows the previous one's rows. After a reconnect it reloads too.

## 7 Accessibility notes
One `h1` per view; the tabs mark the current one with `aria-current`; the status filter is a labelled select; day buttons carry their date and state in their accessible name; errors use `role="alert"`. The browser run includes an axe scan of listings, reservations, calendar and recovery views, desktop and mobile, with no violations.
