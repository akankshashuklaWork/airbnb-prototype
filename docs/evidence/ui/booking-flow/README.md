# Booking flow UI evidence (2026-11-29)

Browser run of the restyled booking flow (`docs/ui-pages/booking-flow.md` section 8) in real Chrome through `playwright-core`, against the real local app (frontend dev server plus the running services), signed in as a throwaway test guest. Method: `run-booking-evidence.mjs` (run from the repository root: `TEST_EMAIL=... TEST_PASSWORD=... node docs/evidence/ui/booking-flow/run-booking-evidence.mjs`). For each page it checks horizontal overflow, runs axe-core on the whole page and on `main`, and saves a full-page screenshot.

## What was real and what was simulated
* **Real:** steps 1 to 3 at 1280, 768 and 375 px on a seeded listing (nothing submitted); **one real booking request** from the test guest for 2027-01-12 to 2027-01-14 on another seeded listing, and its status page (`/trips/...`) at all three widths. The page showed "Requested / Waiting for your host" with the saved price ($289.00 total).
* **Simulated:** the error state ("Your request needs attention") and the saved-request state. The run answered `POST /bookings/request` with a 503 itself (Playwright route), so nothing reached the booking service; the saved request was then checked by reloading the page. The message on screen says "(simulated response)".
* **Not covered:** the live "nights just taken" alert (needs a realtime event from another booking; only the component tests cover it), a screen reader, a touch device, and Safari or Firefox.

## Results
* `results.json` (first run, before the fix below): no horizontal overflow on any of 16 page states; 2 serious axe findings in `main`.
* `results-after-fix.json` (second run, same steps without the real request): no overflow on 13 page states; **0 axe findings in `main`**.
* **Fixed in this change:** the trace ID text in the error box (`ui/States.tsx`) was mid-grey on a pale red tint and failed color-contrast on the desktop and phone error states; it is now the darker grey (`text-ink-2`). This was there before the colour change.
* **Not fixed, outside this page:** on the desktop width only, axe reports `label-content-name-mismatch` (serious) on the header search buttons (`aria-label="Where: Anywhere"` against the visible text "Where Anywhere"). It is the header from US-42, appears on every page, and is already recorded in `docs/ui-pages/property-detail.md`. It needs its own fix.
* The full-page screenshots show the phone's fixed bottom tab bar in the middle of the page; that is how a full-page capture draws a fixed element, not a layout fault.

The test guest and one pending reservation remain in the local development database.
