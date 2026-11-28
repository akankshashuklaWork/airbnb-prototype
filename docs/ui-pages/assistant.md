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

Real-agent Playwright verification was not performed. The matcher, risk, value, fairness, and chair agents are not implemented.
