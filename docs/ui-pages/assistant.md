# AI assistant recommendation card

Story US-50 · Requirements: REQ-UI-08 · Routes: `/assistant` and `/assistant/:taskId`

## Purpose

Show the guest the request, live debate, recommendation, available scores, fairness review, measured evidence, generated explanation, and the decision controls.

## Recommendation data

* The confidence value comes from the final result. Matcher scores come from the matcher's recorded ranking and are shown separately.
* The comparison shows the recommended property and the reported alternative. If a matcher score or alternative is missing, the card says so instead of inventing a value. Listing names are shown instead of property IDs (see the 2026-12-05 note below).
* The fairness section displays the auditor's recorded vote and reason. It does not claim that a vote proves the recommendation is fair. If no vote was reported, the card says that or shows that a reported audit is still in progress.
* Measured evidence and generated explanation use separate sections. Evidence source references are shown when present.

## Guest decisions

* Approve sends an empty body to `POST /ai/tasks/{taskId}/approve`.
* Edit sends required edited text and an optional reason to the same endpoint. This records the guest's edit and does not rerun the search.
* Reject sends a required reason category and written reason to `POST /ai/tasks/{taskId}/reject`.
* Every decision uses an idempotency key. The key and exact body are stored in session storage before sending. An uncertain request can be retried with the same key and body. A recorded approval event clears the pending record.
* No decision controls are shown for a no-match result or a task that is not awaiting approval.

## Verification

The recommendation decision component tests cover score comparison, fairness display, evidence separation, approve, edit, rejection validation, safe retries, storage failure, and accessibility. The frontend test suite, type check, and production build pass.

A real-browser run (headless Chrome at 375, 768 and 1280 px, `docs/evidence/S15/us50-recommendation-decision-browser-*.txt`, screenshots in `docs/evidence/S15/us50/`, repeatable with `node e2e/recommendation-decision.e2e.mjs <folder>` from `frontend/`) used controlled stand-ins for the debate stream and the approve and reject routes and passed 27 checks: the card offers all three decisions, evidence and explanation are both shown, no horizontal scroll, reject without a category or a reason sends nothing, approve sends one request with an Idempotency-Key, after a dropped connection the retry reuses the same key and body, the streamed approval closes the card, and axe (WCAG 2 A and AA) is clean in the page content. That run found a real colour-contrast failure on the caption under the generated explanation (not visible to the jsdom axe tests) and it is fixed in this PR.

Not verified: the edit flow in a browser, a real approval, the real stream and a screen reader. A real-agent Playwright run was not possible: the risk, fairness and chair agents are not implemented (the matcher and value agents are, #98). The desktop header search buttons fail axe `label-content-name-mismatch` (US-42, on every page); that is not part of this page.

## Marketplace-style polish (UI only, 2026-11-29)
Presentation changes only: the request is submitted, validated and streamed exactly as before; decisions, idempotency keys and retries are unchanged.
* **Request page:** a sparkle icon, a larger rounded text box and large "Ask the agents" button, and an "Or start from an example" group of three chips (the ui-spec's "example chips"). A chip only fills the box and moves focus to it; nothing is sent until the guest presses "Ask the agents". The examples carry two nights three weeks from today as `YYYY-MM-DD to YYYY-MM-DD` (a form the request parser reads), computed when the page opens, so they never go stale or lack dates.
* **Debate view:** a decorative icon per agent (reader, matcher, risk, value, auditor, chair) beside its name and status; rounder cards for opinions, challenges and votes; the recommendation card has a heavier shadow and a sparkle on the recommended property.
* **Accessibility fix:** the "What we understood" warnings were a `<ul role="alert">` (axe `listitem`, serious); the alert is now a wrapping `<div>` around the list.
* **Checked:** `tsc --noEmit` clean; the full frontend suite passes (362 tests, none edited). Real Chrome run with a signed-in test guest and two real requests to the running agents (`docs/evidence/ui/assistant/`): no overflow at 1280, 768 and 375 px; axe finds nothing in `main` after the fix; a request with dates ended in a real recommendation. A first example without dates ended in "No place to recommend", which is why the examples now include dates.
* **Not checked:** approving, editing or rejecting in this run, the stream while a debate is still running, a screen reader. The recommendation names properties by ID, not title (existing; resolving titles would need extra listing calls, so it is left for the team to decide).

**Real-agent check and listing names (2026-12-05).**
* Opinions, challenges, answers, votes, the dissent and limitation lists, the fairness box and the "Why not" buttons name each place by its listing title. Any property ID inside agent text is swapped for the title; one `/properties/get` call per distinct place (cached for the page). If the title cannot be found the ID stays. "Source:" citations under Measured evidence keep the raw record reference on purpose (brief 13.6).
* Checked in a real browser against the real agents at 1280 and 390 px: `docs/evidence/S15/us30-real-agents/`.
* A request without calendar dates ("Two nights in San Jose ...") ends in "No place to recommend" because the availability re-check needs dates; demo requests must give dates with the year.

