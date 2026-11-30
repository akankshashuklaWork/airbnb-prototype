# Trips page UI evidence (2026-11-29)

Browser run of `/trips` ("Trips and waitlists", `docs/ui-pages/trips-waitlist.md`) before and after the restyle, in real Chrome through `playwright-core`, against the real local app, signed in as a throwaway test guest. Method: `run-trips-evidence.mjs` (from the repository root: `TAG=before|after TEST_EMAIL=... TEST_PASSWORD=... node docs/evidence/ui/trips/run-trips-evidence.mjs`). For each state it checks horizontal overflow, runs axe-core on the whole page and on `main`, and saves a full-page screenshot (`<TAG>-<width>-<state>.png`, results in `results-<TAG>.json`).

## What was real and what was simulated
* **Real:** the empty state (the test guest has no waitlist entries) and every other request on the page, at 1280, 768 and 375 px.
* **Simulated:** the populated list (all five statuses) and the error state. Playwright answered `POST /waitlist/byGuest` itself, so nothing reached the waitlist service. The entries are synthetic (two seed listing ids and the test guest's real reservation id); the error text says "(simulated response)". Offers, accepting and leaving were **not** exercised in a browser.

## Findings
* **A real bug, before the change:** the page used style names that do not exist in the design tokens (`text-heading-1`, `text-heading-2`, `text-button`, `bg-primary`). The page title and card titles were not styled as headings, and the **"Accept offer" button had a transparent background with white text, so it was invisible on the white page**. Measured in the browser (`results-before.json`): background `rgba(0, 0, 0, 0)`, text `rgb(255, 255, 255)`. Axe did not flag it.
* **After:** the page uses the real tokens and the shared `Button`. "Accept offer" measures 135 x 44 px with background `rgb(200, 16, 46)` (the accent red) and white text, at all three widths.
* No horizontal overflow and 0 axe findings in `main` in both runs (9 states each).
* **Not fixed, outside this page:** on desktop width only, axe reports `label-content-name-mismatch` (serious) on the header search buttons (US-42, every page).

## Not covered
Clicking Accept or Leave, the live update from the realtime gateway, "View booking status" from a card, a screen reader, a touch device, other browsers. The page still names listings by id ("Property property-...") and lists only waitlist entries, not bookings (bookings are on `/dashboard`); both are existing behaviour.
