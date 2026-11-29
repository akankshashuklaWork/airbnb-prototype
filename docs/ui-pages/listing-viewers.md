# Live viewer badge on the booking page — page brief

Story US-17 (extension E3, presence) · Requirement: REQ-EXT-03 · Code: `frontend/src/presence/ViewerCount.tsx` (mounted in `frontend/src/booking/BookingPage.tsx`), tests `frontend/src/presence/presence.test.tsx`, browser check `frontend/e2e/presence.e2e.mjs`. Gateway: `services/realtime-gateway/app/presence.py`.

**Provenance:** US-17 was opened without a page brief (ui-spec 10). This brief was written from the code on 2026-11-29 and checked against the real-browser run saved in `docs/evidence/S4/us17-presence-browser-check.txt`, so the team can review it.

## 1 Purpose
Show a signed-in guest who is planning a stay how many distinct guests are looking at the same listing right now ("3 guests viewing · including you").

## 2 Where and for whom
A line under the listing title on `/book/:propertyId` and on `/property/:propertyId`. Only signed-in guest accounts join and see it; hosts and anonymous visitors neither count nor see a number. The count is per listing, not per date range. The same component is mounted on the property-detail page `/property/:propertyId` (US-44, #114), next to the title: the page joins the listing's room when it opens and leaves it when the guest navigates to another listing, so moving from one listing to the next never leaves the old count behind.

## 3 Project-specific requirements
* **Distinct guests.** Several tabs or devices of one guest count once; the gateway counts distinct guest ids across connections in Redis, shared by every gateway instance.
* **Leases, not just sockets.** The page re-sends `presence_join` every 15 seconds; a membership that is not renewed expires after 40 seconds, so a crashed browser disappears. A clean leave or close removes it at once.
* **Hide, never guess.** If the socket is down, Redis fails, the gateway reports `PRESENCE_UNAVAILABLE`, or no fresh count arrived within 5 seconds, the line disappears. Booking and the live availability notices keep working.
* **Reconnect.** The page reconnects with a growing delay (1 s up to 15 s).

## 4 Component hierarchy
`ViewerCount({propertyId})` renders nothing, or one `<p role="status">` with the count and "guest" or "guests".

## 5 Responsive behaviour
A single line of text; it wraps with the title block. The browser check passes at desktop and mobile widths without overflow.

## 6 Accessibility
`role="status"` so a changed count is announced politely; text uses the secondary ink colour. axe-core (colour contrast included) reports no violations in both captures.

## 7 Not done
Hosts and anonymous visitors are not counted; no capacity test of the gateway (short local runs only); the badge is not shown on the guest dashboard or in search results.
