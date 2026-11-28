# Property detail: gallery, lightbox, sticky booking card — page brief

Story US-44 (property detail page with gallery mosaic, lightbox and a sticky booking card, mobile bottom bar) · Requirement: REQ-UI-04 (title row, image gallery with lightbox, overview/host/amenities/description/reviews, sticky booking card with a bottom bar on mobile; acceptance: the booking card keeps price, dates, guests, availability state, request button and price breakdown visible while scrolling) · Calls `POST /properties/get` and `POST /properties/availability` (action `QUERY`), both public; `POST /hosts/get` (signed-in users only); `POST /properties/save` (guest only). Live: the `property:<id>` channel of the realtime gateway (US-23).

**Provenance:** the page was merged without a page brief (ui-spec 10). This brief was written from the code of pull request #93 (head 6a0d6e9) and checked against a real browser run of that head, so it describes the page as it stands once #93 is on `main`. Section 8 lists what the code or the run shows does not meet the requirement.

## 1 Purpose
Let anyone, signed in or not, look at one stay in detail, check whether chosen nights are free, see a price estimate, and carry the chosen trip into the booking flow with one button.

## 2 Routes
`/property/:propertyId`, public. The address may carry `check_in`, `check_out` (both `YYYY-MM-DD`) and `guests` (1 to 16); the search results (US-43) and the booking card write the same three, so a trip can be shared or reloaded. Dates in the past, a check-out without a check-in, an impossible date or a bad guest count do not break the page: the dates are cleared and a message says "Dates in this link are invalid or have passed. Choose your dates again." (or the guest message). "Request to book" goes to `/book/<propertyId>?check_in=…&check_out=…&guests=…`, which is behind sign-in.

## 3 Project-specific requirements
* **The price is an estimate.** The card shows nights times the nightly price plus the cleaning fee, labelled "Price estimate. Final availability and price are confirmed when you request to book." The booking worker still sets the final price (US-19).
* **Availability is asked, not assumed.** When both dates are valid and at most 30 nights apart the card asks `/properties/availability` and shows "Checking availability...", then "These dates are available." or "These dates are unavailable. Choose a different date range.". The request button is disabled until the answer is "available". A malformed answer is treated as an error, not as "available".
* **Live nights.** The card listens on `property:<id>` for `availability.changed`; if the changed range overlaps the chosen nights it asks again, so a taken night shows without a reload (the push is a hint, the REST answer decides; the same pattern as the booking page).
* **Host details only for signed-in users**, and only name, "Hosting since", "Verified host" and a photo. No contact fields are rendered. A signed-out visitor sees "Sign in to see host profile details."
* **Saving needs a guest.** Visitor: toast "Log in to save stays". Host: "Guest account required". Guest: the heart calls `/properties/save`, with a success or an error toast carrying the trace id.
* **Share** uses the system share sheet where there is one, otherwise copies the address ("Link copied").
* **No Airbnb photos or copy.** Missing or broken photos are replaced by a generated illustration.

## 4 Component hierarchy
```
PropertyDetailPage: loading skeleton (role status) | "This stay could not be found" | "This stay is unavailable" | error + retry
                    | section > header(h1 title, rating, "City, ST", Save, Share)
                        + PropertyGallery(section "Property photos": mosaic, "Show all photos", lightbox dialog "Photos of <title>")
                        + grid:  left: About-the-type, "About this stay", "What this place offers" (amenities), "Meet your host", "Reviews"
                                 right: BookingCard
BookingCard:        desktop (from lg): aside "Booking" (sticky, top 7rem): price, capacity, DateRangePicker, guest stepper, status lines,
                                       price breakdown, "Request to book"
                    below lg: fixed bottom bar (price, dates, "Choose dates" / "Check availability") + sheet dialog "Booking details"
```

## 5 Responsive behaviour
* Desktop (1280): mosaic of up to five photos (one large, four small) and the sticky card in a right-hand column.
* Below `lg` (checked at 768 and 375): a swipeable single photo with Previous/Next, a fixed bottom bar, and the booking fields in a bottom sheet. For a signed-in guest the bar sits above the 4 rem guest tab bar.
* Run at 375, 768 and 1280 px: no horizontal page scroll. Screenshots: `docs/evidence/S2/us44/`.

## 6 States
* Loading: skeleton with "Loading property details". Not found (404 from the service): "This stay could not be found" with a link home. A listing that is not accepting requests: "This stay is unavailable". Other errors: message, trace id, retry.
* Reviews: the rating and count come from the listing; "No guest reviews yet." when the count is 0, otherwise "Individual review text is not available right now." (the reviews service, `/reviews/byProperty`, is not built).
* Host: loading skeleton, alert with "Retry host details", the profile, or the sign-in line.
* Lightbox: counter "n of m", Previous/Next (disabled with one photo), Close; the page behind does not scroll.

## 7 Accessibility notes
One `h1`; sections are labelled by their headings. Status lines are `role="status"`, problems `role="alert"`. The lightbox and the booking sheet are `role="dialog"` with `aria-modal`; focus moves to their close button, Tab stays inside (12 presses checked), Escape closes, and focus returns to the control that opened them. In a real browser, axe (WCAG 2 A and AA) found no violation in the page content on the page, the sheet and the lightbox at all three widths. A screen-reader pass has not been done, and axe was not run with a signed-in session.

## 8 Known gaps (not hidden)
* **The sticky card hides its request button on a laptop-height window.** The card is about 946 px high (the month calendar is always open inside it). At 1280 by 800 it sticks at 112 px from the top, so "Request to book" and the bottom of the price breakdown end at 1033 px, below the window, and cannot be reached until the card leaves its sticky range near the end of the page. REQ-UI-04 asks for them to stay visible. Giving the card a maximum height with its own scroll, or collapsing the calendar into the date fields, would fix it. Measured in `docs/evidence/S2/us44-property-detail-browser-*.txt` ("FOUND").
* **One photo looks unfinished.** Every listing in the load-test data has one photo; the mosaic then fills only the left half of the width and leaves the right half empty (`us44-desktop-real.png`). Not asserted by the run.
* **Reviews are a count only** (see section 6).
* **The Save heart starts as "Save"** on every visit: the page does not ask whether this guest saved the stay already, so a saved stay can look unsaved until the guest presses it.
* **Not run:** the signed-in host card, the save heart and the share button in a browser; a real listing with several photos (a controlled response with six photos was used); hover and focus styling; the live push in a browser (unit tests only); a screen reader.
* **A finding outside this page:** axe reports `label-content-name-mismatch` (serious) on the desktop header search buttons such as `aria-label="Where: Anywhere"`, whose visible text is "Where Anywhere". That header is US-42 and appears on every page. It is a WCAG 2.5.3 (label in name) problem and should get its own fix.
