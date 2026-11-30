# Home and search results: category chips, filter drawer, results grid — page brief

Story US-43 (home and search polish), on top of US-42 (the header search bar) · Requirements: REQ-UI-03 (home/search page, chips, card grid, filter drawer; acceptance: all 5.1 filters reachable in the drawer, skeleton, empty and error states, checked at 375/768/1280) and R-5.1.2 (guest search and filter) · Calls `POST /properties/search`, `POST /properties/facets` (public) and `POST /properties/save` (guest only).

**Provenance:** US-43 was merged in #92 without a page brief (ui-spec 10). This brief was written from the code on 2026-11-28 and checked against a real browser run, so the team can review it. It describes what the code does today. Where the story asked for something the code does not do, section 8 says so.

## 1 Purpose
Let anyone, signed in or not, browse and narrow the stays: pick a category chip, open the filter drawer for price, dates, guests, property type, amenities, minimum rating and sort, and page through the results. Every choice is written into the page address, so a search can be shared, reloaded or reached with the browser's back button.

## 2 Routes
`/` only. Public: no sign-in needed to search. Saving a stay needs a guest account (see section 3). The header search bar (US-42) writes the city, dates and guests into the same address; filters already chosen stay when a new search starts from the header (`preserveFilterParams`), and the page number does not.

## 3 Project-specific requirements
* **The address is the state.** City, `check_in`, `check_out`, `guests`, `min_price`, `max_price`, `property_type`, `amenities` (one per amenity), `min_rating`, `sort` (only when not the default `rating_desc`) and `page` (only when above 1) are all read from the address and written back on every change. Nothing about a search lives only in memory.
* **No hard-coded lists.** Property types, the amenity vocabulary and the price bounds come from `POST /properties/facets`. A type or amenity that is not in that answer is rejected with a message.
* **Bad links are handled, not sent.** An address with a price outside $0 to $10,000, a minimum above the maximum, a rating outside 0 to 5, more than 16 amenities, an unknown sort or an impossible date shows an alert ("This search link contains invalid filters. Clear the filters and try again.") and sends no search. The alert has a "Clear search filters" button.
* **Page size 20.** A page number past the last page is replaced by the last page. "Previous", "Next" and "Page n of m" appear only when there are more than 20 results.
* **Saving needs a guest.** The heart on a card calls `/properties/save`. A visitor gets a toast "Log in to save stays"; a signed-in host gets "Guest account required". While a save is in flight the heart is disabled; a failure shows an error toast with the trace id.
* **Cards open the listing.** The city line of a card is a link to `/property/<id>`, carrying the searched dates and guests (US-44, `docs/ui-pages/property-detail.md`).
* **Photos.** The card shows the listing's first image with its alt text; if it does not load, or there is none, a generated placeholder is used. No Airbnb photos or copy.
* **A slow search ends.** A search or facets request that takes longer than 20 seconds becomes "Loading took too long. Please try again." with a retry.

## 4 Component hierarchy
```
Home:         section > header(h1 "Explore stays" or "Stays in <city>", live count line "n stays", "Filters (n)" button)
                + category chips (group "Property categories": "All stays" + one chip per type from facets)
                + [facets-failed note with "Retry filters"]
                + results (h2 sr-only "Search results"):
                    invalid link alert | ErrorState(+retry) | 8 card skeletons | EmptyState("No stays match your search")
                    | ul "Search results"(PropertyCard x up to 20) + nav "Search result pages"
                + FilterDrawer
FilterDrawer: portal > dialog "Filters"(header: "Close filters", "Clear all")
                > form: Price per night (two range sliders, bounds from facets) · Dates (calendar) · Guests (stepper, 0 to MAX_GUESTS)
                  · Property type (radios: Any type + types) · Amenities (checkboxes) · Minimum rating (select) · Sort (select)
                  + validation alert + preview error
                > sticky footer: live preview count ("Updating results...", "Show 225 stays") and the submit button
```

## 5 Responsive behaviour
* Cards: 1 column on a phone, 2 from `sm`, 3 from `lg`, 4 from `xl`. The category chips scroll sideways inside their own row; the page itself does not scroll sideways.
* The drawer is a bottom sheet on a phone and a right-hand panel from `sm` up. The page behind it does not scroll while it is open.
* Checked at 375, 768 and 1280 px against the real property-service: no horizontal page scroll at any of them. Screenshots (home, drawer, filtered, empty) at all three widths: `docs/evidence/S3/us43/`.

## 6 States
* Loading: "Finding available stays..." and 8 card skeletons. The previous results are not kept on screen while a new search loads.
* Empty: "No stays match your search" with "Clear filters" (clears dates, guests and every filter, keeps the city).
* Error: the server's message with its trace id and "Try again". Facets failing does not block the results: the chips and drawer lists are empty, with a note and "Retry filters".
* Filter count on the button: price range, type, amenities, rating, dates, guests and a non-default sort each count once (the run in section 5 shows "Filters (2)" for one amenity plus a sort).
* Drawer: while open, the footer shows a live count for the draft choices (a second search, 250 ms after the last change). Apply is disabled while a draft is invalid, and the reason is shown in an alert.

## 7 Accessibility notes
One `h1`. The count line and the drawer footer are polite live regions; the invalid-link and draft-validation messages are `role="alert"`. The drawer is `role="dialog"`, `aria-modal`, labelled by its heading; opening it moves focus to "Close filters", Tab and Shift+Tab stay inside it, Escape closes it and focus returns to the "Filters" button (all three checked in a browser run). Chips are toggle buttons (`aria-pressed`). Controls in the drawer have a visible label and a touch target of at least 44 px for checkboxes and radios. Automated axe checks run in the component tests (`frontend/src/pages/home.test.tsx`). A screen-reader pass has not been done.

## 8 Known gaps (not hidden)
* The story lists a date picker, price slider and guest stepper in the drawer: all three exist (sliders for price, the shared calendar for dates, a stepper for guests). The browser run does not exercise the sliders, the calendar inside the drawer or the signed-in save heart; those are covered only by the component tests.
* The previous results disappear while a new search loads (skeletons); keeping them visible during a refresh, as the host console does, would feel smoother.
* REQ-UI-03 also asks for card hover and focus states. The browser run did not check them (the component tests cover the card's accessible names only).
* There is no `favicon.ico`, so the browser logs a 404 for it on every page.
* (Closed by US-44.) The cards were plain text until the listing page existed; they now link to it.

## 9 Marketplace-style polish (UI only, 2026-11-29)
Presentation changes only: no change to routes, API calls, search parameters or save logic.
* **Category strip:** the pill chips became icon-above-label tabs with an underline on the selected one (`ui/CategoryTab.tsx`, Lucide icons by property type, a house for unknown types). Still toggle buttons with `aria-pressed` and the same accessible names ("All stays", "Cabin"). The icon is decorative.
* **Card photo carousel:** a card with two or more photos gets previous/next buttons (44 px targets; always visible on touch, fade in on hover or focus elsewhere), position dots and a polite "Photo n of N" status for screen readers. One photo: nothing changes. Home passes the listing's existing `images` array.
* **Card look:** larger corner radius (rounded-xl) and a translucent dark heart button (white outline, filled red on white when saved).
* **Filters button:** a sliders icon next to the label.
* **Checked:** `tsc --noEmit` clean; the full frontend suite passes (362 tests, none edited); the `/design` page checked in a browser (category strip, carousel next button and dots). Not checked: the real Home page with data (the backend was not running, so the API proxy returned 502), the new elements at 375/768/1280, axe in a browser, screen reader. No new screenshots are saved under `docs/evidence/` yet.

**Review notes (2026-11-30, #123):** checked in real Chrome against the real property-service at 375, 768 and 1280 px (`frontend/e2e/marketplace-polish.e2e.mjs`, output in `docs/evidence/S3/ui-marketplace-polish-*.txt`): no overflow, axe-core clean including colour contrast, category tabs selectable by keyboard (Enter writes `?property_type=` and `aria-pressed` follows), carousel Next/Previous reachable by keyboard and announcing "Photo n of N" (checked on the `/design` demo card, because every real listing has one photo). Two things were fixed in review: the white heart icon measured 2.9 to 3.1:1 over real photos, so the unsaved heart's circle is now 55% black (5.5 to 5.9:1 on the same photos), and the header search buttons were named "Where: Anywhere" while their visible text reads "Where Anywhere", which axe reports as a serious label-in-name violation; the colon is gone and the names are now e.g. "Where Anywhere".

