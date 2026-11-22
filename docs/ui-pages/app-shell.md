# App shell (header, auth guard, toasts, live-connection badge) — page brief

Owner: P1 (story US-03) · Requirements: REQ-UI-02/03 (shell, navigation), REQ-UI-10 (accessibility), REQ-SEC-01 (token handling) · Written before implementation (ui-spec 10).

## 1 Purpose
The frame every page lives in: knowing who is signed in, keeping signed-out visitors away from private pages, keeping guests and hosts out of each other's pages, announcing important events without blocking, and showing whether live updates are connected. It carries no business content of its own.

## 2 Interaction patterns used (described generically)
Sticky header with brand on the left and account actions on the right; sign-in required pages bounce to the login page and return after sign-in; a single non-blocking toast for rare important events; a small status badge for the live connection that only appears when something is wrong.

## 3 Project-specific requirements
* US-03 / ui-spec 3: `ProtectedRoute`, `RoleGuard`, `ToastHost`, `ErrorBoundary`, `ConnectionBadge`, `apiClient`, `useAuth`, `useWebSocket`.
* Token: bearer JWT from `/auth/login`, kept for the browser session only (session storage), cleared on logout and on 401.
* Errors show `error.code` and the `trace_id` (ui-spec 3, 6).
* The realtime gateway (US-23, owner P3) is not built yet: the badge must degrade quietly and never break a page.

## 4 Component hierarchy
```
App
 +- AuthProvider (session, login, logout, auto-logout at token expiry)
 |   +- ToastProvider (polite live region, max 1 visible)
 |       +- ErrorBoundary (friendly fallback + trace-less retry)
 |           +- Header (brand, nav, account actions, ConnectionBadge)
 |           +- main#content
 |           |    +- ProtectedRoute -> RoleGuard -> page
 |           +- Footer
```

## 5 Responsive behaviour
* < 640 px: header actions collapse to icon-sized touch targets (>= 44 px), toast spans the width.
* >= 640 px: header actions shown with text; toast anchored bottom-right.

## 6 States
* Loading: the guard shows a skeleton while the stored session is checked (no flash of the login page).
* Signed out: private routes redirect to `/login` and return after sign-in.
* Wrong role: an EmptyState explains the page is for the other role, with a link home.
* Error: ErrorBoundary shows ErrorState with a retry; API errors carry code and trace id.
* Live connection: hidden when connected; "Reconnecting" or "Live updates unavailable" otherwise.

## 7 Accessibility notes
Toast is a `role="status"` polite live region (never steals focus); guards never leave a blank page; the badge has text, not only colour; header actions are real buttons or links with visible focus; skip link already first in tab order. Verification: component tests plus `vitest-axe`.
