# AI assistant UI evidence (2026-11-29)

Browser run of the restyled assistant pages (`docs/ui-pages/assistant.md` section "Marketplace-style polish") in real Chrome through `playwright-core`, against the real local app (frontend dev server plus the running services, the agents as separate processes), signed in as a throwaway test guest. Method: `run-assistant-evidence.mjs` (from the repository root: `TEST_EMAIL=... TEST_PASSWORD=... node docs/evidence/ui/assistant/run-assistant-evidence.mjs`). For each page it checks horizontal overflow, runs axe-core on the whole page and on `main`, and saves a full-page screenshot.

## What was real
* The request page at 1280, 768 and 375 px, and clicking the first example chip (the box is filled with the chip's text at all three widths).
* **Two real requests to the AI service** from the test guest, each run to a finished recommendation by the real agents. Neither was approved or rejected.
  * First run (`results-first-run.json`): the example chip had no dates, so the agents could not re-check availability and the result was "No place to recommend". That showed the examples were a poor start, so they now carry two nights three weeks from today, written `YYYY-MM-DD to YYYY-MM-DD` (a form the request parser reads).
  * Second run (`results.json`, the screenshots): with dates, the chair recommended a property (61% confident) and the Approve / Edit / Reject buttons were shown.
* Parsing used the deterministic rules ("AI parsing was unavailable; deterministic rules were used"), because the local model was not used in this run.

## Results
* No horizontal overflow on any of the 9 page states in either run.
* First run: axe found two issues in `main` on the debate page at every width: the "What we understood" warnings list was a `<ul role="alert">` (its items were not in a list: `listitem`, serious, and `aria-allowed-role`, minor). It was there before this change. Fixed by putting the `role="alert"` on a wrapping `<div>` (`assistant/DebateView.tsx`).
* Second run: **0 axe findings in `main`** on all 9 states.
* **Not fixed, outside this page:** on desktop width only, axe reports `label-content-name-mismatch` (serious) on the header search buttons (US-42, every page; see `docs/ui-pages/property-detail.md`).

## Not covered
Approve, edit and reject in this browser run (they write a decision; the card's own tests and `docs/evidence/S15/us50/` cover them), the live stream while the debate is still running (the run waits for the result), a screen reader, a touch device, other browsers. The recommendation still names properties by ID, not title (existing behaviour, noted in the brief).

Two test tasks and the test guest remain in the local development database.
