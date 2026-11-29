# Reviews and host replies — page brief

Story US-05 · Requirements: REQ-REV-01, REQ-REV-02, REQ-REV-03, REQ-GW-05 · Code: `frontend/src/reviews/` (`PropertyReviewsPage.tsx`, `ReviewPanel.tsx`, `ReviewEditor.tsx`, `ReviewContent.tsx`, `data.ts`), tests in `frontend/src/reviews/reviews.test.tsx`, browser check `frontend/e2e/reviews.e2e.mjs`.

**Provenance:** US-05 was opened without a page brief (ui-spec 10). This brief was written from the code on 2026-11-29 and checked against the real-browser run saved in `docs/evidence/S11/us05-reviews-browser-check.txt`, so the team can review it.

## 1 Purpose
Let a guest rate and review a stay that has finished, let the owning host reply once, and let anyone read a property's reviews with its average rating.

## 2 Routes
* `/property/:propertyId/reviews` — public list ("Guest reviews"), five per page. A host who owns the property also sees a reply form under each review without a reply.
* `#review` section of the trip page (`/trips/:reservationId`, `ReviewPanel` inside `BookingStatusPage`) — guest only, and only for the guest's own reservation. Visiting `/trips/<id>#review` moves focus to the "Your review" heading.

## 3 Project-specific requirements
* **Eligibility is decided by the service, not the page.** `POST /reviews/create` accepts a reservation that is the caller's, CONFIRMED and past check-out; otherwise the page shows the service's message. One review per reservation and one reply per review; a 409 on submit is recovered by loading the saved review or reply, so a double click or a retry never shows an error for work that succeeded.
* **Form input survives failure.** A failed publish keeps the rating and text and shows the error with its trace id.
* **Limits.** Review text 4,000 characters, reply 2,000, with a live counter. A rating of 1 to 5 is required for a review. Messages say what to fix and are announced with `role="alert"`.
* **Reply access.** Only the host whose id equals the property's `host_id` sees the reply form; a failed ownership lookup is stated, and the reviews stay readable.
* **No invented numbers.** The average and count come from the service summary; with no reviews the page says "No reviews yet".

## 4 Component hierarchy
```
PropertyReviewsPage: section > h1 "Guest reviews" + property title + status line
   + [error + retry] | loading | summary line ("4.50 out of 5 · 12 reviews") + ul "Guest reviews"(li: h2 "Guest review", ReviewContent, [ReviewEditor reply])
   + nav "Review pages" (Previous / Next, only past 5 reviews) + "Explore stays" link
ReviewPanel (trip page): section#review > h2 "Your review" + dates line + status + (loading | error + retry | ReviewContent | ReviewEditor) + "Read all guest reviews" link
ReviewEditor: form > [Rating select] + textarea with counter and hint + alert + Publish button
```

## 5 Responsive behaviour
Single column, readable width (`max-w-3xl`); controls are 44 px high. The browser check passes at 1280 and 375 px with no horizontal overflow.

## 6 Accessibility
Labelled controls, `aria-invalid` and `aria-describedby` on invalid fields, `role="status"` for publish and loading messages, focusable section heading for the `#review` link. axe-core (colour contrast included) reports no violations in the 19 captures of the browser script.

## 7 Not done
Guest-wide review history (needs a query contract); showing the review count on the property detail page; a cancellation can race after the eligibility read (documented in the service README).
