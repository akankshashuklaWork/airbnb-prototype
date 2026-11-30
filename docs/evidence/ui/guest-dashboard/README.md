# Guest dashboard UI evidence (2026-11-29)

Browser run of `/dashboard` (`docs/ui-pages/guest-dashboard.md`) before and after the restyle, in real Chrome through `playwright-core`, against the real local app, signed in as a throwaway test guest. Method: `run-dashboard-evidence.mjs` (from the repository root: `TAG=before|after TEST_EMAIL=... TEST_PASSWORD=... node docs/evidence/ui/guest-dashboard/run-dashboard-evidence.mjs`). For each state it checks horizontal overflow, runs axe-core on the whole page and on `main`, and saves a full-page screenshot (`<TAG>-<width>-<state>.png`, results in `results-<TAG>.json`). Three widths: 1280, 768, 375 px.

## What was real and what was simulated
* **Real (`real`):** every request answered by the running services for the test guest, who has one pending reservation, no saved places, no messages and no review activity: mostly empty states, plus the live analytics charts.
* **Simulated (`populated-simulated`, `saved-error-simulated`):** Playwright answered `POST /bookings/byGuest`, `/properties/saved` and `/threads/byUser` itself with synthetic rows (two real seed listing ids; reservation ids like `res-demo-1`), and answered the saved list with a 503 ("simulated response") for the error state. Nothing was sent to those services for those states. The sections' titles are still looked up for real from `/properties/get`.

## Findings
* The page already used real design tokens (unlike `/trips`), so this is a look-and-feel pass, not a bug fix.
* **Before:** every link was accent red and underlined (row titles, section links, actions); the section links were a plain text row.
* **After:** section links are pills; row titles are dark and bold (red and underlined only on hover); "Explore stays" is a bordered button; each stay and saved place has a small decorative photo (the listing's first photo from `/properties/get` when there is one, else the generated illustration); unread messages are a tinted badge; panels are rounder with a soft shadow. Text, headings and links keep their names.
* No horizontal overflow and 0 axe findings in `main` in both runs (9 states each).
* **Not fixed, outside this page:** on desktop width only, axe reports `label-content-name-mismatch` (serious) on the header search buttons (US-42, every page).

## Not covered
Paging through a section with more than three rows, the "nights" and review forms inside the Reviews section, the analytics period select, the live refresh, a screen reader, a touch device, other browsers. The action links inside the Reviews and Recommendation activity sections (`PastStayReview`, `ActivityAnalytics`) and the charts (the US-51 chart kit) were left as they were; those links are still red and underlined. Saved places have no photo field in their API answer, so they always show the generated illustration.
