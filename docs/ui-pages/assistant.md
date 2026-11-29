# AI assistant recommendation card

Story US-50 · Requirements: REQ-UI-08 · Routes: `/assistant` and `/assistant/:taskId`

## Purpose

Show the guest the request, live debate, recommendation, available scores, fairness review, measured evidence, generated explanation, and the decision controls.

## Recommendation data

* The confidence value comes from the final result. Matcher scores come from the matcher's recorded ranking and are shown separately.
* The comparison shows the recommended property and the reported alternative. If a matcher score or alternative is missing, the card says so instead of inventing a value. Property IDs are shown because this flow does not resolve them to listing names.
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
