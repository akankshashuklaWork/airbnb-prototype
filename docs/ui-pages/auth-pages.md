# Login, register (guest / host), account — page brief

Owner: P1 (story US-03, using US-01/US-02 APIs) · Requirements: REQ-GW-01, REQ-USR-01/02, REQ-UI-02, REQ-UI-10, REQ-SEC-01 · Written before implementation (ui-spec 10).

## 1 Purpose
Let a visitor become a guest or a host, sign in, see that they are signed in, and sign out. `/account` shows the signed-in person's own profile as proof the token works end to end. These pages are deliberately plain: the hero pages (search, property, booking) come with later stories.

## 2 Interaction patterns used (described generically)
Centred single-column card on a white page; a segmented choice between "Guest" and "Host" on login; inline field errors under each input and one summary error for server problems; a link to the other form ("New here? Sign up"); after sign-in, return to the page the visitor first asked for.

## 3 Project-specific requirements
* `/login`, `/register/guest`, `/register/host` (ui-spec 1) call `/auth/login`, `/guests/create`, `/hosts/create`. After a successful registration the visitor is signed in automatically.
* Client rules mirror the server: valid email, password 8-72 characters (spaces kept, never trimmed), names required.
* `409 DUPLICATE_EMAIL` becomes "That email already has an account" on the email field; other errors show the server message with its `trace_id`.
* Role-aware landing after sign-in: guests `/`, hosts `/host`. `/account` works for both. Private pages use ProtectedRoute / RoleGuard.
* The password is never stored in the browser and never shown in an error.

## 4 Component hierarchy
```
Login:      main > section.card > h1 + RoleChoice(fieldset: Guest | Host) + form(TextField email, TextField password, Button) + error alert + link to register
Register:   main > section.card > h1 + form(TextFields..., Button) + link to login      (guest: first name, last name; host: name)
Account:    main > h1 + profile summary (definition list) + sign-out Button  [loading skeleton | ErrorState with retry]
HostConsole main > h1 + EmptyState "Listings arrive with US-11"
```

## 5 Responsive behaviour
* < 640 px: card is full width with 16 px padding, buttons full width.
* >= 640 px: card max width 448 px, centred.

## 6 States
* Loading: submit button shows a spinner and is disabled; account page shows a skeleton.
* Empty: host console shows a friendly "nothing here yet" state.
* Success: sign-in navigates away; registration signs in and navigates.
* Error: field errors (`role="alert"` tied by `aria-describedby`), server error summary with code and trace id, network error says the server cannot be reached.

## 7 Accessibility notes
One `h1` per page; every input labelled; the Guest/Host choice is a `fieldset` with a `legend` and real radio inputs; errors are announced; focus moves to the first invalid field after a failed submit; 44 px targets; password field has the right `autocomplete` values (`current-password` / `new-password`). Verification: component tests plus `vitest-axe` on all three forms.
