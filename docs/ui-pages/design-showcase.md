# Design showcase (`/design`) — page brief

Owner: P1 (story US-41) · Requirements: REQ-UI-01, REQ-UI-10, REQ-UI-11 · Written before implementation, as the team's page protocol requires (ui-spec 10).

## 1 Purpose
One internal page that renders every reusable component in every state (default, hover, focus, disabled, loading, error, empty). It lets the team see the whole design system at once, review accessibility in one place, and gives automated checks (component tests and axe) a single target. It is not part of the guest/host product.

## 2 Interaction patterns used (described generically)
Marketplace card with large image, rounded corners and a save heart; filter chips as toggle buttons; status pills with icon plus text; skeleton cards while loading; friendly empty and error states with a retry action; a small spec sheet of tokens (colour, type, spacing, radius, shadow).

## 3 Project-specific requirements
* REQ-UI-01: tokens defined once; reusable components only, no page-specific styling.
* REQ-UI-05 (status components): reservation states are shown as polished labels, never raw database values (Requested, Approved, Declined, Cancelled, Unavailable), and the five agent states (Waiting, Processing, Completed, Timed out, Failed).
* REQ-UI-10: accessible by construction (labels, focus ring, keyboard, contrast per the verified token table).
* REQ-UI-11: project name appears as plain text, with the unaffiliated disclaimer in the footer; own generated imagery; Lucide icons only.

## 4 Component hierarchy
```
App
 +- SkipLink
 +- Header (brand text + nav)           <- segmented search arrives with US-42
 +- main#content
 |   +- DesignShowcase
 |       +- Section "Tokens"            colour swatches (with contrast notes), type scale, radii, shadows
 |       +- Section "Buttons"           Button x variants x sizes x states, IconButton
 |       +- Section "Inputs"            TextField (default, hint, error, disabled)
 |       +- Section "Chips"             FilterChip (off/on)
 |       +- Section "Status"            StatusPill (reservation states, agent states)
 |       +- Section "Ratings & price"   Rating, Price
 |       +- Section "Cards"             PropertyCard (normal, saved, long title), PropertyCardSkeleton
 |       +- Section "States"            EmptyState, ErrorState
 +- Footer (unaffiliated disclaimer)
```

## 5 Responsive behaviour
* < 640 px: single column, sections stacked, buttons wrap, card grid 1 column, side padding 16 px.
* 640-1023 px: card grid 2 columns, padding 24 px.
* >= 1024 px: card grid 3 columns, content max width 1280 px, padding 40 px.
* No horizontal scrolling at 375 px (checked later with Playwright).

## 6 States
* Loading: PropertyCardSkeleton and Button `loading` are shown as examples.
* Empty: EmptyState with a clear next action.
* Error: ErrorState with message, retry button and a copyable trace id.
* Success: Toast arrives with a later story; status pills show the success tone.

## 7 Accessibility notes
Skip link first in tab order; one `h1`; section headings in order; every input labelled; errors tied with `aria-describedby` and `aria-invalid`; icon-only buttons require `aria-label` (enforced by TypeScript); toggle buttons use `aria-pressed`; colour is never the only signal (every status has icon + text); focus ring 2 px with offset on every interactive element; `prefers-reduced-motion` disables transitions. Verification: component tests plus `vitest-axe` now; `@axe-core/playwright` on hero pages later. Note: jsdom cannot check colour contrast, so contrast is verified through the token table (computed ratios in ui-spec 7.2) and later in a real browser.
