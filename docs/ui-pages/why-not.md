# "Why not another property?" panel

Extension E2 (US-32) · Requirements: R-13.6, REQ-UI-08 · Code: `frontend/src/assistant/WhyNot.tsx`, shown inside the recommendation card on `/assistant/:taskId` · Route: `GET /ai/tasks/{task_id}/why-not/{property_id}` (`docs/api-specification.md` section 8)

## Purpose

After a recommendation, let the guest pick another property the agents considered and see, from the stored debate, why it was not chosen: its rank, how its score compares with the winner's, which factors differ, which limit of the request it missed, and the smallest tested change that would put it first.

## What is shown

* **Choices.** The runner-up first, then the other properties any agent ranked, ordered by the best position any agent gave, at most five. The recommended property is never offered. If there is nothing to compare the panel is not shown. Property IDs are shown, as on the rest of the card.
* **Status line.** One plain sentence for each status the route returns (outscored, decided by the written rule, filtered out, not available, left out by the search, not among the candidates, no recommendation).
* **Measured comparison.** Rank of N, combined score against the winner's, the gap, and a table of only the factors that differ (agent, factor, this property, recommended, signed difference in score points). A factor with no difference is left out. Request limits the property missed ("you asked for 2, it has 1"), the availability check when one was recorded, and the measured evidence items.
* **What would change the result.** The route re-runs the matcher, value and risk scoring with one change at a time (lower price, a requested amenity, a cleared risk signal). The panel shows the smallest change that puts the property first and the rank it would then have, or says that none of the tested changes would.
* **Summary.** The route's fixed-template sentence, in its own box labelled as written from a template filled with the numbers above. Measured numbers and generated text are in separate sections (R-13.6).

## States

Loading ("Comparing…", `role="status"`), a 404 ("We could not find that property in this request", no retry), a 409 ("The comparison is not ready yet", with "Try again"), any other failure (with "Try again"). The trace id of a failed request is shown. Choosing another property cancels the request in flight and replaces the result.

## Accessibility

The choices are buttons with `aria-pressed`; the result sits in a polite live region; each part is a labelled region with a heading; the factor table has a caption and column headers and, because it scrolls sideways on a phone, is a focusable labelled region (axe in a real browser found this; it is fixed and covered by a test).

## Responsive behaviour

One column; the table scrolls inside its own box on a phone. No horizontal page scroll at 375, 768 and 1280 px.

## Verification

* `frontend/src/assistant/WhyNot.test.tsx`: 11 tests (choice order and limit, the request sent, measured numbers apart from the summary, the equal-factor row left out, a missing flipping change, request limits, 409 with retry, 404, switching property, axe).
* `frontend/e2e/why-not.e2e.mjs`: real Chrome at 375, 768 and 1280 px, axe, no overflow, no console errors; screenshots and output in `docs/evidence/S15/why-not/` and `docs/evidence/S15/why-not-*.txt`.

## Not verified

The browser check uses a controlled stand-in for the debate stream and the why-not route, so it proves the page, not the backend. The route itself was checked against real stored debates (`docs/evidence/E2/us32/`). Not run against the live agents (they were not running), not checked with a screen reader, and the panel only offers properties the agents ranked: a property outside the pool can be compared through the route but the page has no way to pick one.
