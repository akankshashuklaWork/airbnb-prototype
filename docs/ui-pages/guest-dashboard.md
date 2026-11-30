# Guest dashboard: trips, saved stays, messages — page brief

Story US-46 · Requirements: REQ-UI-06 (dashboards), REQ-UI-09, REQ-UI-10 · Code: `frontend/src/dashboard/GuestDashboard.tsx`, tests in `frontend/src/dashboard/dashboard.test.tsx`, browser check `frontend/e2e/dashboard.e2e.mjs`.

**Provenance:** US-46 was opened without a page brief (ui-spec 10). This brief was written from the code on 2026-11-29 and checked against the real-browser run saved in `docs/evidence/S12/us46-dashboard-browser-check.txt`, so the team can review it.

## 1 Purpose
Give a signed-in guest one page that shows their upcoming stays, past stays, saved stays and latest conversations, their reviews and host replies for past stays, and their recommendation and activity numbers, and says plainly what is not available instead of showing made-up numbers.

## 2 Routes
`/dashboard`, guest accounts only. A visitor is sent to sign in; a host account is refused and the account menu sends hosts to `/host`.

## 3 Project-specific requirements
* **Independent sections.** Upcoming, History, Saved and Reviews each load on their own, three rows per page, with their own loading, empty, error (with trace id and retry) and Previous/Next states. A failed section does not hide the others.
* **Messages show the latest three.** `POST /threads/byUser` takes `user_id` and `page` only (api-specification 5), pages itself at 20 and rejects any other field with HTTP 422. The section therefore asks for page 1, shows the newest three conversations and, when there are more, says "Showing the latest 3 of N conversations. Open the inbox for the rest." (it has no Previous/Next). Until 2026-11-30 it sent a `page_size` field and failed on the real service every time; mocked tests had accepted it (found by `frontend/e2e/real-stack-audit.e2e.mjs`).
* **Real endpoints only.** `POST /bookings/byGuest` (upcoming true or false), `POST /properties/saved`, `POST /threads/byUser`, and `POST /properties/get` to label each stay. Every request has a deadline and is cancelled when the section changes or unmounts.
* **Upcoming vs history.** Upcoming means check-out in the future (including a stay in progress); history means check-out today or earlier.
* **Reviews (US-46 #116, US-05).** The Reviews section pages the guest's past stays three at a time, independently of History; each card shows the stay, the guest's published review and the host's reply, or "You haven't reviewed this stay yet" with a "Review this stay" link to `/trips/<reservation>#review`. A reviewed stay that was cancelled afterwards keeps its published review. If the review service fails, that card shows its own error and retry, and the rest of the page is unaffected.
* **Activity (US-08, `docs/ui-pages/activity-dashboards.md`).** Recommendation activity and Analytics are real; the page says what is not available (individual recommendation history).
* **Links.** A stay opens `/trips/<reservation>`; a saved active stay opens `/property/<property>` (the detail page; booking starts there); a conversation opens `/messages/<thread>`; an inactive saved stay shows "Not accepting bookings" and no link.

## 4 Component hierarchy
```
GuestDashboard (ProtectedRoute > RoleGuard guest)
  header: h1 "Guest dashboard" + "Explore stays" link + nav "Dashboard sections" (seven in-page links)
  PagedSection x4 (Upcoming, History, Saved; Reviews as cards): section(h2) > loading | ErrorState+retry | ul rows | empty text, pager row
  PagedSection latestOnly (Messages): the newest three rows, a "showing the latest 3 of N" line, no pager
  PagedSection "Reviews": one PastStayReview card per past stay; GuestActivity: Recommendation activity and Analytics (US-08)
```

## 5 Responsive behaviour
Single column, maximum width 64rem. Rows stack at phone width and sit side by side from `sm`. The section links wrap rather than scroll. The browser check passes at 1280, 768 and 375 px with no horizontal overflow.

## 6 Accessibility
Each section is a labelled region with a focusable heading; links and buttons are at least 44 px high; the loading state has a status role. axe-core (colour contrast included) reports no violations in the five captures.

## 7 Not done
Individual recommendation-task history, and a single guest-wide review history: the Reviews section looks up one past stay at a time through the existing property-review route, so a very long history costs one request per stay on the page; a guest-wide route would need a new contract.

## Marketplace-style polish (UI only, 2026-11-29)
Presentation changes only: the requests, paging, loading and error states, section order and link targets are unchanged.
* **Section links:** pills (a horizontally scrolling row on a phone) instead of a row of red underlined text.
* **Rows:** titles are dark and bold with an underline and the accent colour only on hover; a small decorative photo (hidden on a phone) beside each stay (the listing's first photo from the `/properties/get` call the row already made, else the generated illustration) and each saved place (generated illustration; the saved list has no photo field); unread messages are a tinted badge; "Explore stays" is a bordered button; panels are rounder with a soft shadow.
* **Left alone:** the action links inside Reviews and Recommendation activity, and the charts (US-51 chart kit).
* **Checked:** `tsc --noEmit` clean; the full frontend suite passes (362 tests, none edited). Real Chrome before and after at 1280, 768 and 375 px (`docs/evidence/ui/guest-dashboard/`): the real state for the test guest (mostly empty sections), a simulated populated state and a simulated saved-list error; no overflow; axe 0 findings in `main`.
* **Not checked:** paging, the review forms, a screen reader.
