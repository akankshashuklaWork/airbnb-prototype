# Trips and waitlists

## Purpose

Give signed-in guests one place to review their waitlist entries and act on time-limited offers for cancelled dates.

## Main flow

1. A guest chooses dates and guest count on a property page.
2. If the full date range is unavailable, the guest can join its waitlist.
3. A cancellation can produce a private offer held for 15 minutes.
4. The guest accepts to submit a normal booking request or leaves the waitlist.
5. An accepted request continues through the standard host approval or instant-book flow.

## States

- Waiting: show dates, guest count, and a leave action.
- Offered: show the expiry time, accept action, and leave action.
- Accepted: link to the normal booking status page.
- Expired or left: show the final status with no active actions.

## Accessibility

- Use page and entry headings to provide a semantic outline.
- Show loading updates with status text and request errors with alert text.
- Use descriptive button names and disable actions while a request is running.
- Keep date, guest count, and status values in a definition list.
- Keep offer actions keyboard operable.

## Alternative considered

An offer could immediately confirm a reservation, but that would bypass the existing host approval and instant-book rules. Acceptance therefore submits a standard booking request and keeps the existing booking lifecycle.

## Marketplace-style polish (UI only, 2026-11-29)
Presentation changes only: loading, leaving, accepting, the 10-second refresh and the live `waitlist.*` updates are unchanged.
* **Fixed:** the page used style names that are not in the design tokens (`text-heading-1`, `text-button`, `bg-primary`), so the title looked like plain text and the "Accept offer" button was white text on a transparent background (invisible). It now uses the real tokens and the shared `Button` (primary for "Accept offer", secondary for "Leave waitlist" and "Refresh").
* **Cards:** rounded, with a soft shadow; each shows a status badge (icon plus the same label text as before, with a tone per status), and dates and guests in the same definition list with decorative icons. The offer notice is a tinted panel with the same text.
* **Empty state:** an icon, the same heading and text, and an "Explore stays" link.
* **New link (navigation only):** "Looking for your bookings? See your dashboard." The page lists only waitlist entries; bookings are on `/dashboard`. Whether Trips should also list bookings is a product decision left to the team (it would need the dashboard's booking request on this page).
* **Checked:** `tsc --noEmit` clean; the full frontend suite passes (362 tests, none edited). Real Chrome before and after at 1280, 768 and 375 px (`docs/evidence/ui/trips/`): the real empty state; the populated list and error state simulated; no overflow; axe 0 findings in `main`.
* **Not checked:** accepting or leaving an entry in a browser, the live update, a screen reader. Listings are still named by id.
