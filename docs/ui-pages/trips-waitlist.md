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
