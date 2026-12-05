# Property detail: gallery, lightbox, sticky booking card — page brief

Story US-44 (property detail page with gallery mosaic, lightbox and a sticky booking card, mobile bottom bar) · Requirement: REQ-UI-04 (title row, image gallery with lightbox, overview/host/amenities/description/reviews, sticky booking card with a bottom bar on mobile; acceptance: the booking card keeps price, dates, guests, availability state, request button and price breakdown visible while scrolling) · Calls `POST /properties/get` and `POST /properties/availability` (action `QUERY`), both public; `POST /hosts/get` (signed-in users only); `POST /properties/save` and `POST /properties/saved` (guest only). Live: the `property:<id>` channel of the realtime gateway (US-23).

**Provenance:** the page was written without a page brief (ui-spec 10). This brief was written from the code of pull request #93 and checked against a real browser run of it (`docs/evidence/S2/`). The review of #93 found three defects (the sticky card hid its request button on a laptop-height window, a one-photo gallery filled half the width, and the Save heart ignored an earlier save); all three are fixed in the same PR and are described here as fixed. Section 8 lists what is still open.

## 1 Purpose
Let anyone, signed in or not, look at one stay in detail, check whether chosen nights are free, see a price estimate, and carry the chosen trip into the booking flow with one button.

## 2 Routes
`/property/:propertyId`, public. The address may carry `check_in`, `check_out` (both `YYYY-MM-DD`) and `guests` (1 to 16); the search results (US-43) and the booking card write the same three, so a trip can be shared or reloaded. Dates in the past, a check-out without a check-in, an impossible date or a bad guest count do not break the page: the dates are cleared and a message says "Dates in this link are invalid or have passed. Choose your dates again." (or the guest message). "Request to book" goes to `/book/<propertyId>?check_in=…&check_out=…&guests=…`, which is behind sign-in.

## 3 Project-specific requirements
* **The price is an estimate.** The card shows nights times the nightly price plus the cleaning fee, labelled "Price estimate. Final availability and price are confirmed when you request to book." The booking worker still sets the final price (US-19).
* **Availability is asked, not assumed.** When both dates are valid and at most 30 nights apart the card asks `/properties/availability` and shows "Checking availability...", then "These dates are available." or "These dates are unavailable. Choose a different date range.". The request button is disabled until the answer is "available". A malformed answer is treated as an error, not as "available".
* **Live nights.** The card listens on `property:<id>` for `availability.changed`; if the changed range overlaps the chosen nights it asks again, so a taken night shows without a reload (the push is a hint, the REST answer decides; the same pattern as the booking page).
* **Host details only for signed-in users**, and only name, "Hosting since", "Verified host" and a photo. No contact fields are rendered. A signed-out visitor sees "Sign in to see host profile details."
* **Saving needs a guest.** Visitor: toast "Log in to save stays". Host: "Guest account required". Guest: the page first looks for the stay in the guest's saved list (`/properties/saved`, 50 a page, at most 20 pages) so the heart shows "Saved" when it already is; if that lookup fails the heart stays "Save" and pressing it still works. The heart calls `/properties/save`, with a success or an error toast carrying the trace id.
* **Share** uses the system share sheet where there is one, otherwise copies the address ("Link copied").
* **View event (2026-12-04).** Once the listing has loaded, the page sends `POST /events/ingest` in client mode (`property.viewed`, `source: detail`, a `session_id` kept in `sessionStorage`), so the host funnel's "Views" and "Views to requests" have data. The host viewing their own listing is not counted. The call is fire-and-forget: a failure never shows on the page. analytics-service removes repeats from one session for the same listing within the same minute.
* **No Airbnb photos or copy.** Missing or broken photos are replaced by a generated illustration.

## 4 Component hierarchy
```
PropertyDetailPage: loading skeleton (role status) | "This stay could not be found" | "This stay is unavailable" | error + retry
                    | section > header(h1 title, rating, "City, ST", Save, Share)
                        + PropertyGallery(section "Property photos": mosaic, "Show all photos", lightbox dialog "Photos of <title>")
                        + grid:  left: About-the-type, "About this stay", "What this place offers" (amenities), "Meet your host", "Reviews"
                                 right: BookingCard
BookingCard:        desktop (from lg): aside "Booking" (sticky, top 7rem, never taller than the window):
                                       price (fixed) · DateRangePicker + guest stepper (this part scrolls inside the card)
                                       · status lines, price breakdown, "Request to book" (fixed at the bottom)
                    below lg: fixed bottom bar (price, dates, "Choose dates" / "Check availability") + sheet dialog "Booking details"
```

## 5 Responsive behaviour
* Desktop (1280): a mosaic that always fills the width: 1 photo full width, 2 side by side, 3 to 5 as one large tile plus the others (up to five tiles), and the sticky card in a right-hand column. The card is never taller than the window: the calendar and guest stepper scroll inside it, while the availability line, price breakdown and "Request to book" stay in view.
* Below `lg` (checked at 768 and 375): a swipeable single photo with Previous/Next, a fixed bottom bar, and the booking fields in a bottom sheet. For a signed-in guest the bar sits above the 4 rem guest tab bar.
* Run at 375, 768 and 1280 px: no horizontal page scroll. Screenshots: `docs/evidence/S2/us44/`.

## 6 States
* Loading: skeleton with "Loading property details". Not found (404 from the service): "This stay could not be found" with a link home. A listing that is not accepting requests: "This stay is unavailable". Other errors: message, trace id, retry.
* Reviews (US-05, #113): the "Reviews" section is the `PropertyReviews` component of `docs/ui-pages/reviews.md`: the exact average and count from the review service, the persisted reviews with owner replies, five per page with Previous and Next, and a reply form for the property's own host. If the review service fails, the section shows its own error with a retry and the booking card still works. Long review text wraps on a phone.
* Host: loading skeleton, alert with "Retry host details", the profile, or the sign-in line.
* Lightbox: counter "n of m", Previous/Next (disabled with one photo), Close; the page behind does not scroll.

## 7 Accessibility notes
One `h1`; sections are labelled by their headings. Status lines are `role="status"`, problems `role="alert"`. The lightbox and the booking sheet are `role="dialog"` with `aria-modal`; focus moves to their close button, Tab stays inside (12 presses checked), Escape closes, and focus returns to the control that opened them. In a real browser, axe (WCAG 2 A and AA) found no violation in the page content on the page, the sheet and the lightbox at all three widths. A screen-reader pass has not been done, and axe was not run with a signed-in session.

## 8 Known gaps (not hidden)
* **Reviews are the persisted reviews** (the count-only wording in the first version of this brief is out of date since #113).
* **Not run in a browser:** the signed-in host card, the save heart and the share button (component tests only; the saved lookup is tested including a stay on a second page and a failing list); a real listing with several photos (a controlled response with six photos was used); hover and focus styling; the live push; a screen reader; the swipe gesture on a touch screen.
* **Sticky card, measured:** with a long listing at 1280 by 800 the card sticks at 112 px, is 674 px high, and "Request to book" ends at 761 px of the 800 px window. Windows much shorter than that are not tested.
* **Size:** the pull request adds about 1400 lines of product code and tests, over the 400-line rule. It was not split after the fact.
* **A finding outside this page:** axe reports `label-content-name-mismatch` (serious) on the desktop header search buttons such as `aria-label="Where: Anywhere"`, whose visible text is "Where Anywhere". That header is US-42 and appears on every page, home included. It is a WCAG 2.5.3 (label in name) problem and needs its own fix. The page-content scans in the run are clean.

## 9 Marketplace-style polish (UI only, 2026-11-29)
Presentation changes only: no change to routes, API calls, availability, save or booking logic.
* **Amenity icons:** each row in "What this place offers" has a Lucide icon chosen from the amenity name (`ui/AmenityIcon.tsx`; Wifi, kitchen, parking, pool, air conditioning, heating, TV, laundry, gym, pets, workspace, bath; any other amenity gets a check mark). The icon is decorative (`aria-hidden`); the amenity name is unchanged text.
* **"Show all photos":** a grid icon next to the label on the phone and desktop buttons. The accessible name is still "Show all photos".
* **Booking card:** a slightly stronger shadow (`shadow-md`) so the sticky card reads as raised.
* **Checked:** `tsc --noEmit` clean; the full frontend suite passes (362 tests, none edited); a real listing with the running backend at 1280, 768 and 375 px shows no horizontal scroll, two amenity rows with icons, and a 44 px "Show all photos" button on the phone. Not checked: a listing with several photos (the seeded listing has one, so the mosaic was not seen), axe in a browser for the new elements, a screen reader. No new screenshots are saved under `docs/evidence/`.

**Review notes (2026-11-30, #123):** the page was rerun in real Chrome with real data at 375, 768 and 1280 px: axe-core clean (the header search button finding that `property-detail.e2e.mjs` used to print is fixed), no overflow, "Show all photos" at least 44 px high on a phone. See `docs/evidence/S3/ui-marketplace-polish-*.txt`.

