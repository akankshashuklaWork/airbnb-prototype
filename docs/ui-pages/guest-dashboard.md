# Guest dashboard: trips, saved stays, messages — page brief

Story US-46 · Requirements: REQ-UI-06 (dashboards), REQ-UI-09, REQ-UI-10 · Code: `frontend/src/dashboard/GuestDashboard.tsx`, tests in `frontend/src/dashboard/dashboard.test.tsx`, browser check `frontend/e2e/dashboard.e2e.mjs`.

**Provenance:** US-46 was opened without a page brief (ui-spec 10). This brief was written from the code on 2026-11-29 and checked against the real-browser run saved in `docs/evidence/S12/us46-dashboard-browser-check.txt`, so the team can review it.

## 1 Purpose
Give a signed-in guest one page that shows their upcoming stays, past stays, saved stays and latest conversations, and says plainly which sections (reviews, recommendation activity, analytics) are not available yet instead of showing made-up numbers.

## 2 Routes
`/dashboard`, guest accounts only. A visitor is sent to sign in; a host account is refused and the account menu sends hosts to `/host`.

## 3 Project-specific requirements
* **Independent sections.** Upcoming, History, Saved and Messages each load on their own, three rows per page, with their own loading, empty, error (with trace id and retry) and Previous/Next states. A failed section does not hide the others.
* **Real endpoints only.** `POST /bookings/byGuest` (upcoming true or false), `POST /properties/saved`, `POST /threads/byUser`, and `POST /properties/get` to label each stay. Every request has a deadline and is cancelled when the section changes or unmounts.
* **Upcoming vs history.** Upcoming means check-out in the future (including a stay in progress); history means check-out today or earlier.
* **Unavailable is stated, not faked.** Reviews, Recommendation activity and Analytics show an "is not available yet" panel until US-05 and US-08 land. No review, recommendation or chart numbers are shown.
* **Links.** A stay opens `/trips/<reservation>`; a saved active stay opens `/book/<property>`; a conversation opens `/messages/<thread>`; an inactive saved stay shows "Not accepting bookings" and no link.

## 4 Component hierarchy
```
GuestDashboard (ProtectedRoute > RoleGuard guest)
  header: h1 "Guest dashboard" + "Explore stays" link + nav "Dashboard sections" (seven in-page links)
  PagedSection x4 (Upcoming, History, Saved, Messages): section(h2) > loading | ErrorState+retry | ul rows | empty text, pager row
  Panel x3 (Reviews, Recommendation activity, Analytics): section(h2) with the "not available yet" text
```

## 5 Responsive behaviour
Single column, maximum width 64rem. Rows stack at phone width and sit side by side from `sm`. The section links wrap rather than scroll. The browser check passes at 1280, 768 and 375 px with no horizontal overflow.

## 6 Accessibility
Each section is a labelled region with a focusable heading; links and buttons are at least 44 px high; the loading state has a status role. axe-core (colour contrast included) reports no violations in the five captures.

## 7 Not done
Review history, recommendation history and analytics (waiting for US-05 and US-08); a guest-wide review or task history needs a query contract that does not exist yet.
