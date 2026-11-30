# Log-in and sign-up UI evidence (2026-11-29)

Browser run of the restyled `/login`, `/register/guest` and `/register/host` (`docs/ui-pages/auth-pages.md`, section "Marketplace-style polish") in real Chrome through `playwright-core`, against the real local app (frontend dev server plus the running services), signed out. Method: `run-auth-evidence.mjs` (from the repository root: `TEST_EMAIL=... TEST_PASSWORD=... node docs/evidence/ui/auth-pages/run-auth-evidence.mjs`). For each page state it checks horizontal overflow, runs axe-core on the whole page and on `main`, and saves a full-page screenshot.

## What was real
* Seven page states at 1280, 768 and 375 px (21 in all): log in, Host selected, client validation errors, a **real wrong-password answer from the login service** (a made-up email and password, so nothing is created and no real account name appears in the screenshots), guest sign-up, sign-up validation errors, host sign-up.
* One real sign-in with a throwaway test guest, which landed on `/` (the guest home).
* Nothing was registered in this run; the sign-up forms were only filled to trigger validation.

## Results
* `results-first-run.json`: no horizontal overflow; 3 serious axe findings in `main`, all the same one: the "Reference: trace-..." line under the server error used `text-ink-3` on the pale red box (`color-contrast`). It was there before this change. Fixed by `text-ink-2` in `pages/Login.tsx` (shared by the sign-up page).
* `results.json` (second run): no overflow on 21 states; **0 axe findings in `main`**.
* **Not fixed, outside these pages:** on desktop width only, axe reports `label-content-name-mismatch` (serious) on the header search buttons (US-42, every page; see `docs/ui-pages/property-detail.md`).

## Not covered
A successful sign-up in the new design (it would create an account), the server's duplicate-email answer, a screen reader, a touch device, other browsers. The first run's screenshots showed the throwaway test email in the wrong-password example; they were replaced by this run's, which use an address that does not exist.
