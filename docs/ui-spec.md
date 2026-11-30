# UI Specification (Design Pack — Stage 4)

**Status:** DRAFT v1 · **Traces to:** R-3.1, R-5.1, R-5.2, R-7.31, R-8.*, R-13.4 · Stack: React + TypeScript + Tailwind (Vite). **Updated 2026-11-12:** the team wants a polished, Airbnb-*inspired* (not copied) marketplace look — see 7–17 for the design direction, design system, per-page protocol and the effort consequences. 1–6 remain the functional spec (routes, flows, components); 7+ governs how it looks and how pages are built.

## 1. Roles, routes and navigation

| Route | Role | Screen | Key API / WS |
|---|---|---|---|
| `/login`, `/register/guest`, `/register/host` | public | Auth | `/auth/login`, `/guests/create`, `/hosts/create` |
| `/` and `/search` | guest (public view) | Search + filters + results | `/properties/search` |
| `/property/:id` | guest | Details, save, reserve, presence, live availability | `/properties/get`, `/reviews/byProperty`, `/bookings/request`, WS `property:<id>` |
| `/trips` | guest | Booking history: upcoming / past / cancelled, review prompts, waitlist | `/bookings/byGuest`, `/waitlist/byGuest` |
| `/trips/:id` | guest | Reservation detail + **live status timeline** | `/bookings/get`, WS `user:<id>` |
| `/saved` | guest | Saved properties | `/properties/saved` |
| `/messages`, `/messages/:threadId` | guest, host | Inbox + conversation | `/threads/*`, `/messages/*`, WS |
| `/profile` | guest, host | Edit/delete profile | `/guests/*`, `/hosts/*` |
| `/assistant` | guest | **AI recommendation** request + live debate + approval | `/ai/*`, WS stream |
| `/assistant/:taskId` | guest | Debate view / replay of a finished task | `/ai/tasks/*` |
| `/dashboard/guest` | guest | Guest analytics | `/analytics/guest/dashboard` |
| `/host/listings`, `/host/listings/new`, `/host/listings/:id` | host | My listings + editor + availability calendar | `/properties/*` |
| `/host/reservations` | host | Requests inbox: approve / decline / cancel | `/bookings/byProperty`, `/bookings/approve|decline|cancel` |
| `/dashboard/host` | host | Host analytics | `/analytics/host/dashboard` |
| `/ops/platform`, `/ops/ai`, `/ops/trace/:traceId` | any authenticated | Platform + AI dashboards, trace explorer | `/analytics/platform|ai|trace` |

```mermaid
flowchart LR
  L[Login / Register] --> G{role}
  G -- guest --> S[Search] --> D[Property detail] --> R[Reserve → Trip status]
  S --> A[AI Assistant → live debate → approve → Reserve]
  G --> T[Trips] & SV[Saved] & M[Messages] & GD[Guest dashboard]
  G -- host --> H[My listings] --> HE[Editor + availability]
  G --> HR[Reservation inbox] & HM[Messages] & HD[Host dashboard]
  S & HR --> OPS[Ops: Platform · AI · Trace]
```

## 2. Wireframes (key screens)

**Search** (`/search`)
```
┌──────────────────────────────────────────────────────────────────────────┐
│ Logo   [Search] [Assistant] [Trips] [Saved] [Messages]        (user ▾)  │
├──────────────────────────────────────────────────────────────────────────┤
│ City [San Jose   ]  Check-in [  ] Check-out [  ]  Guests [2]  [Search]  │
│ Price [min]–[max]  Type [Any ▾]  Min rating [4.5 ▾]  Sort [Rating ▾]    │
│ Amenities: [x] kitchen [x] parking [ ] wifi [ ] pool …                   │
├────────────────────────────┬─────────────────────────────────────────────┤
│ 23 results   cache: HIT 6ms│                                             │
│ ┌────────────┐ Sunny 1BR … │  $189/night  ★4.7 (63)   [♡ save]          │
│ │ photo      │ APARTMENT·2 │  kitchen · parking · wifi                  │
│ └────────────┘             │                                             │
│ … (pagination)                                                            │
└──────────────────────────────────────────────────────────────────────────┘
```
Cache indicator (`HIT/MISS/BYPASS`, ms) is shown on purpose — it is demo evidence for Core #4.

**Property detail** (`/property/:id`)
```
│ Title · ★ rating (n reviews) · host (response rate/time)     [3 people viewing now]  (E3)
│ Amenities · description · reviews list
│ ┌── Reserve ─────────────────────────┐
│ │ [check-in] [check-out] guests [2]  │   ⚠ banner (live): "These dates were just booked"  (RT-01)
│ │ $189 × 2 nights + cleaning + fee   │
│ │ [ Request to book ]  / [Join waitlist] (when unavailable)
│ └────────────────────────────────────┘
```
Unavailable dates are greyed from `availability` QUERY and **updated live** via WebSocket; the submit button re-checks and shows the server's `409/REJECTED` reason if stale.

**Trip status** (`/trips/:id`) — timeline fed by WebSocket: `Request received (PROCESSING)` → `Pending host` → `Confirmed / Declined / Rejected(reason)`; shows `trace_id` (copy button) so the demo can jump to the trace explorer.

**Host reservation inbox** (`/host/reservations`)
```
│ Filter [Pending ▾] [Property ▾]                                           │
│ reservation-52c1… Asha R. · Dec 2–4 · 2 guests · $431   [Approve][Decline]│
│   ↳ if conflict: toast "Dates no longer available — request auto-declined" │
```

**AI Assistant** (`/assistant`) — *must show actual agent progress, never just a spinner (R-7.31)*
```
┌ Ask: [ Two nights in San Jose for two, under $250, parking, kitchen, 4.5+ ] [Ask] ┐
│ Plan (plan-77…)         ① parse ✔ ② pool(18) ✔ ③ rankings ▶ ④ disagree ○ ⑤ debate ○ ⑥ verify ○ ⑦ approve ○ │
│ Agents    matcher ✔ 0.8s   risk ✔ 1.1s   value ▶ …      auditor (waits for round 1)            │
│ Round 0   matcher → Property A (0.91)  │ risk → Property B (0.88) │ value → Property A (0.84)     │
│ Disagreement 0.50 ▮▮▮▯▯   ⚑ Chair challenge → risk: "Show evidence that B is safer than A"       │
│           ⚑ Chair challenge → auditor: "Was a good property ignored or a signal over-weighted?" │
│ Round 2   votes: matcher KEEP A · risk SWITCH→B?  · value KEEP A · auditor ABSTAIN (reason ▾)    │
│ Verdict   ★ Property A · confidence 0.74 · outcome RESOLVED_BY_RULE · dissent: risk (B safer)   │
│           risks: 2 cancellation complaints …   [Explain in plain language ▾]  [why not B? ▾] (E2)│
│           [ Approve ]  [ Edit text ]  [ Reject ▾ reason ]      → then [Request to book]        │
│ ⏱ first update 0.8 s · challenge 6.2 s · verdict 11.4 s      trace-8f1c… [open trace]           │
└──────────────────────────────────────────────────────────────────────────────────────────────┘
```
Expandable rows show the raw stored message (agent, topic, offset, JSON). Missing/late agent shows an amber "timed out — continuing with 2 of 3" chip and the limitation note.

**Dashboards** — each tab uses real data only (REQ-OBS-03):
Guest: bookings/30 days (bar), status summary (donut), saved activity (line), avg match score (number), approvals (stacked bar). Host: funnel, occupancy, avg nightly price, revenue trend, cancellations, rating trend, response time. Platform: events by topic, consumer lag, throughput, retries, DLQ, rejected envelopes, workflow latency + **trace_id filter box**. AI: agent timeline, disagreement size, challenge count, votes, dissent rate, precision@10, recall@10, approval categories.

## 3. Component inventory

| Group | Components |
|---|---|
| Shell | `AppLayout`, `NavBar`, `ProtectedRoute`, `RoleGuard`, `ToastHost`, `ErrorBoundary`, `ConnectionBadge` (WS state) |
| Data/hooks | `apiClient` (adds JWT, `X-Trace-Id`, `Idempotency-Key`), `useAuth`, `useWebSocket(channel)` (reconnect, resubscribe, REST refetch on reconnect), `useAiStream(taskId)` (replay + live), `usePolling` |
| Search/property | `SearchForm`, `FilterPanel`, `AmenityChecklist`, `PropertyCard`, `PropertyGrid`, `CacheBadge`, `Pagination`, `PropertyDetail`, `ReviewList`, `PresenceBadge`, `AvailabilityCalendar`, `PriceBreakdown`, `ReserveCard`, `WaitlistButton` |
| Trips/booking | `TripList`, `StatusTimeline`, `ReservationCard`, `CancelDialog`, `ReviewForm` |
| Host | `ListingForm`, `ListingTable`, `HostAvailabilityEditor`, `ReservationInbox`, `ApproveDeclineButtons` |
| Messaging | `ThreadList`, `ChatWindow`, `MessageInput` |
| AI | `AssistantPrompt`, `PlanStepper`, `AgentStatusRow`, `RoundPanel`, `OpinionCard`, `ChallengeCard`, `VoteTable`, `VerdictCard`, `DissentNote`, `ApprovalBar`, `RawMessageDrawer`, `WhyNotPanel`, `LatencyStrip` |
| Dashboards | `StatTile`, `BarChart`, `LineChart`, `DonutChart`, `FunnelChart`, `TopicTable`, `LagTable`, `TraceFilter`, `TraceTimeline` (charts via one library, e.g. Recharts — to be confirmed in S0) |

## 4. Real-time interaction flows

1. **Booking status:** after `202 PROCESSING` the page subscribes to `user:<guestId>`; events `booking.status` update `StatusTimeline`; if the socket drops, `ConnectionBadge` turns amber and the page refetches `/bookings/get` on reconnect.
2. **Collaborative availability (13.4):** `property:<id>` channel pushes `availability.changed`; `AvailabilityCalendar` greys the nights immediately and `ReserveCard` shows the warning; client logs `receive_ts` for latency measurement.
3. **AI debate:** `useAiStream` opens the WS, receives replayed history then live messages (ordered by `seq`) and updates `PlanStepper`, `AgentStatusRow`, `RoundPanel` incrementally; `state_change AWAITING_APPROVAL` enables `ApprovalBar`; approve/reject posts with an `Idempotency-Key`.

## 5. States and testability

Every screen has loading, empty and error states (error shows `error.code` + `trace_id`). Interactive elements carry `data-testid` (`search-submit`, `reserve-submit`, `status-timeline`, `approve-btn`, `ai-round-0`, …) so Playwright tests can drive the **real** system. Accessibility baseline: labels on inputs, keyboard focus order, color is never the only status signal.

## 6. UI build order (vertical slices)

Each UI part is built **with** its slice, not afterwards: shell + auth (US-03) → listing editor (US-11) → search (US-12) → reserve + trip status (US-19) → host inbox (US-20) → live updates (US-23) → messaging/reviews (US-04/05) → assistant + debate view (US-30/36) → dashboards (US-08/24/38). **Polish ladder (13):** functional first, then design-system polish on the hero pages.

---

## 7. Design direction (from the team brief, 2026-11-12)

**Goal:** a spacious, premium-feeling vacation-rental marketplace that feels familiar to someone who has used one, implemented independently. Principles: clean white surfaces · generous spacing · rounded cards · large imagery · minimal clutter · soft borders/subtle shadows · strong hierarchy · modern type · simple navigation · mobile-first for the guest side · elegant hover/focus. **The guest app must not look like an admin dashboard**; the host area may be more dashboard-like but uses the same components.

### 7.1 Originality rules (hard rules, checked in PR review)
| Do | Do not |
|---|---|
| Use general marketplace patterns: card grid, segmented search bar, filter chips + drawer, image gallery, sticky booking card | Use Airbnb's logo, wordmark or typeface, its signature brand colour, icons, photos, copy or any copied code |
| **Project name: "Airbnb Prototype"** (team decision 2026-11-12; it matches the professor's assignment title "Airbnb Style Rental and Booking Platform"). It appears as **plain text only** — no Airbnb logo/wordmark styling — next to a simple original icon drawn by the team. Every page footer carries the unaffiliated disclaimer (7.1a) | Reproduce an Airbnb screen pixel-for-pixel or its exact text |
| Own accent colour (crimson red `#C8102E`, below; not Airbnb's lighter coral-pink), own icon set (**Lucide**, ISC licence), own copy | Present the project as affiliated with any real company |
| Original imagery (12) | Download/scrape listing photos |

**7.1a Required disclaimer** (footer of every page and in the README): *"Airbnb Prototype is an educational course project. It is not affiliated with, endorsed by, or sponsored by Airbnb, Inc."*

> **Trade-off recorded:** using "Airbnb" in the product name is the team's choice and it matches the assignment title, but it is the one place this spec departs from the earlier "no Airbnb trademarked branding" rule in the team's UI brief. It is mitigated by text-only use, the disclaimer, and no Airbnb visual assets. If the instructor objects, rename in one place (`frontend/src/brand.ts` + README) — the name is deliberately not hard-coded elsewhere.

### 7.2 Design tokens (Tailwind 4 `@theme` block; single source `frontend/src/styles/index.css`)
| Token | Value | Contrast (computed by script, WCAG) |
|---|---|---|
| `text-primary` | `#111827` | 17.7 : 1 on white |
| `text-secondary` | `#4B5563` | 7.6 : 1 |
| `text-muted` | `#6B7280` | 4.8 : 1 (AA for normal text) |
| `accent` | `#C8102E` (crimson red; changed from teal on 2026-11-29 at the team's request) | 5.9 : 1 on white; white text on it 5.9 : 1 |
| `accent-hover` | `#A50E25` | white text 7.8 : 1 |
| `accent-soft` (chip/selected bg) | `#FFE4E6` | accent text on it 4.9 : 1 |
| Status — success / warning / danger / info | `#166534`/`#DCFCE7`, `#92400E`/`#FEF3C7`, `#B91C1C`/`#FEE2E2`, `#1D4ED8`/`#DBEAFE` | text-on-bg 6.5 / 6.4 / 5.3 / 5.5 : 1 |
| `border-subtle` (cards, dividers — decorative) | `#E5E7EB` | n/a |
| `border-input` (form controls) | `#6B7280` | 4.8 : 1 — **must not use `#9CA3AF` (2.5 : 1 fails the 3 : 1 rule for UI components)** |
| `focus-ring` | 2 px `#1D4ED8` + 2 px white offset | 6.7 : 1 |
| Font | **Inter** (SIL OFL, via `@fontsource/inter`), system-ui fallback | — |
| Type scale (size/line-height) | display 32/40 · h1 28/36 · h2 22/28 · h3 18/24 · body 16/24 · small 14/20 · caption 12/16; weights 400/500/600 | — |
| Spacing | 4 px base (Tailwind scale); page gutters 16 (mobile) / 24 (tablet) / 40 (desktop); max content width 1280 | — |
| Radius | `sm` 8 · `md` 12 · `lg` 16 (cards, images) · `xl` 24 (modals/sheets) · `full` (chips, pills, search bar) | — |
| Shadow | `sm` 0 1px 2px rgb(0 0 0/.06) · `md` 0 4px 12px rgb(0 0 0/.10) (hover/popover) · `lg` 0 12px 32px rgb(0 0 0/.16) (modal) | — |
| Motion | 150 ms ease-out for hover/press; 250 ms for panels; **`prefers-reduced-motion` disables transforms and fades** | — |

Light theme only (dark mode is out of scope).

## 8. Design system (reusable components — no page-specific duplicate styling)

Build with **Radix UI primitives** (accessible behaviour) + Tailwind classes; one `ui/` folder; every component has loading/disabled/error variants where relevant and is shown on a `/design` showcase route (also used as the accessibility test target).

| Group | Components |
|---|---|
| Actions | `Button` (primary/secondary/ghost/danger; sm/md/lg; `loading`), `IconButton` (requires `aria-label`), `Link` |
| Inputs | `TextField`, `TextArea`, `Select`, `Checkbox`, `Switch`, `RangeSlider` (price; two thumbs, keyboard + numeric inputs), `DateRangePicker`, `GuestStepper` (adults/children/infants → total), `SearchField` — all with label, hint, `aria-invalid` + `aria-describedby` error text |
| Filters | `FilterChip` (toggle, `aria-pressed`), `FilterBar`, `FilterDrawer` (side drawer ≥ md, bottom sheet on mobile), `AmenityChecklist`, `ActiveFilterSummary` |
| Surfaces | `Card`, `PropertyCard`, `Modal` (focus trap, Esc, return focus), `Drawer`, `Popover`, `Tabs`, `Tooltip`, `Accordion` |
| Feedback | `StatusPill` (8.1), `Toast` (polite live region; max 1 visible; for rare important events only), `Skeleton` (card, text, chart), `EmptyState`, `ErrorState` (message + retry + copyable `trace_id`), `InlineAlert`, `ProgressStepper` |
| Content | `Avatar`, `Rating` (★ + number + count), `Price` (per night / total), `Badge`, `Gallery` + `Lightbox`, `AvailabilityCalendar`, `SectionHeader`, `MetricCard`, `Sparkline` |
| Charts | thin wrappers over **Recharts**: `BarChartCard`, `LineChartCard`, `DonutCard`, `FunnelCard`, `TableCard` — light grid, one accent + neutral palette, text alternatives (`<table>` toggle) |
| Real-time | `ConnectionBadge`, `LiveRegion` (aria-live announcer), `FlashOnChange` (subtle highlight when a value updates) |
| AI | `AgentStatusRow`, `AgentAvatar`, `RoundSection`, `OpinionCard`, `ChallengeCard`, `VoteChip`, `ConfidenceMeter`, `DisagreementMeter`, `VerdictCard`, `EvidenceList`, `ExplanationBlock` |

### 8.1 Status components (never show raw database values)
| Backend value | Pill label | Tone / icon | Helper text |
|---|---|---|---|
| (202 / no row yet) `PROCESSING` | Sending request | neutral · spinner | "We're checking availability" |
| `PENDING` | Requested | info · clock | "Waiting for the host" |
| `CONFIRMED` | Approved | success · check | "Your stay is confirmed" |
| `DECLINED` | Declined | danger · x | host reason or "Dates were taken" |
| `REJECTED` + `reason_code` | Unavailable | warning · calendar-x | mapped reason (e.g. `DATES_UNAVAILABLE` → "These dates just got booked") |
| `CANCELLED` | Cancelled | neutral · ban | who cancelled + reason |
| `EXPIRED` | Expired | neutral · clock-off | — |
| Agent: waiting / processing / completed / timed out / failed | Waiting · Processing · Completed · Timed out · Failed | neutral · info(pulse) · success · warning · danger | e.g. "Timed out after 15 s — continuing with 2 of 3" |

**Backend contract note:** the `agents.*.status` values in `GET /ai/tasks/{id}` and the WS stream must be exactly `WAITING | PROCESSING | COMPLETED | TIMED_OUT | FAILED` (API spec updated).

## 9. Header, navigation and the segmented search

* **Header (sticky, white, 1 px subtle bottom border on scroll):** left = "Airbnb Prototype" text wordmark with the team's own icon (not Airbnb's logo or typeface); centre = segmented search pill; right = "Become a host" / "Host console" (role-aware), **Assistant** link, notification dot (live), account menu (avatar → menu: Trips, Saved, Messages, Profile, Dashboard, Log out).
* **Segmented search (desktop ≥ lg):** one pill with five parts — **Where · Check-in · Check-out · Guests · [Search]**. Clicking a segment opens a popover anchored to it (city suggestions from `/properties/facets` · `DateRangePicker` · `GuestStepper`); Tab/Shift-Tab moves between segments, arrow keys inside popovers, Esc closes, selected values summarised in the pill. Roving-tabindex semantics, proper `combobox` pattern for Where.
* **Compact (< lg):** a single rounded "Where to? · Dates · Guests" pill; tap opens a full-screen sheet with the same fields stacked and a sticky "Search" button.
* **Mobile navigation:** bottom tab bar (Explore · Saved · Trips · Messages · Profile) for guests; hamburger for host console.
* **Categories strip** on Home (horizontally scrollable chips): derived from property types + curated filters (Top rated, Instant book, With kitchen, With parking, Budget-friendly) — uses real filter parameters, not decoration.

## 10. Per-page development protocol (mandatory — from the team brief)

Before implementing **any** page, its owner writes a **page brief** (`docs/ui-pages/<page>.md`, ≤ 1 page, included in the PR) containing: **(1)** purpose · **(2)** Airbnb-style interaction patterns being used (described generically, no copying) · **(3)** project-specific requirements (REQ/US IDs) · **(4)** component hierarchy (tree) · **(5)** responsive behaviour per breakpoint · **(6)** loading / empty / success / error states · **(7)** accessibility notes. Only then implement. Priorities when trade-offs arise: **visual hierarchy → usability → responsiveness → accessibility → consistency → performance** (accessibility is a release gate regardless of order: no page merges with an open axe violation of serious/critical impact).

Brief template:
```
# <Page> — brief
1 Purpose · 2 Patterns · 3 Requirements (REQ-…, US-…) · 4 Component tree · 5 Responsive (sm/md/lg) · 6 States (loading/empty/success/error) · 7 A11y
```

## 11. Pages, fidelity tiers and responsive behaviour

**Fidelity tiers** — the team wants everything polished; the schedule cannot afford that (16), so we make the choice explicit:
* **Hero (full polish):** Home/Search (+ cards, filters), Property detail (gallery + sticky booking card), Booking flow + status, AI Assistant (request → live debate → recommendation → approval).
* **Standard (design-system components, minimal custom layout):** Trips, Saved, Messages, Profile, Reviews, Host console (listings, reservations, availability calendar), all dashboards.

| Page | Key patterns (generic) | Responsive behaviour | States to design |
|---|---|---|---|
| **Home / Search** (hero) | Category chips, responsive card grid, filter drawer with live result count, price range slider, amenity checkboxes, save heart | Grid 1 col (< 640) · 2 (≥ 640) · 3 (≥ 1024) · 4 (≥ 1280); filters = bottom sheet on mobile; sticky compact header | Skeleton cards · empty ("No stays match — loosen price or dates" + clear-filters) · error (retry + trace id) |
| **Property cards** | Large 4 : 3 image, rounded 16, heart top-right, location + rating row, one-line category/description, price/night, "Available Dec 2–4" when dates set | Image carousel dots on hover (desktop) / swipe (touch) | Hover lift (shadow-md) · focus ring · skeleton |
| **Property detail** (hero) | Title row (rating · reviews · location · save/share), 1 + 4 image mosaic with "Show all photos" lightbox, two-column body, **sticky booking card** | < lg: mosaic becomes swipe carousel, booking card becomes bottom sticky bar that opens a sheet | Loading skeleton · not-found · dates-unavailable banner (live) · stale-submit rejected message |
| **Booking flow** (hero) | 3 steps: Review trip → Message host (optional) → Confirm & request; price breakdown incl. cleaning + service fee + total; polished status page | Single column on mobile; summary collapses into an accordion | Submitting · `PENDING` success · `REJECTED(reason)` · error with retry (same `Idempotency-Key`) |
| **AI Assistant** (hero) | Natural-language box with example chips; **parsed-requirements chips** (editable view); live debate timeline with polite announcements for agent status and debate updates; verdict card; approval bar | Rounds stack vertically; agent rows collapse to avatars + status; raw JSON in drawer | Parsing · debating (per-agent status) · partial (timed-out chip) · failed · awaiting approval · approved/edited/rejected |
| **Messaging** | Two-pane inbox: thread list (avatar, last message, time, property context, unread) ↔ conversation (bubbles, timestamps, delivery ticks SENT/DELIVERED/READ) | **Mobile: list view → conversation view with back button** | Empty inbox · sending · failed-to-send retry |
| **Guest dashboard** | Sections as lightweight cards: Upcoming · History · Saved · Messages · Reviews · Recommendation activity · Analytics (5 required charts) | Stacked sections; charts full width | Per-card skeletons / empty |
| **Host console** | Metric cards, listing cards, reservation requests list with approve/decline, availability calendar (month view; click-drag to block), charts (funnel, occupancy, revenue, rating, response) | Sidebar → top tabs on tablet; single column on mobile | Per-section states; conflict toast "Dates no longer available" |
| **Platform / AI dashboards** | Same card + chart components; trace filter box | Cards reflow 1–3 columns | Live-updating; empty before traffic |

## 12. Imagery (originality + licensing + offline)

The professor's Property entity has no image field, but the gallery needs images, so we add `property_images` (database-design) with ≥ 3 per property. **Seed images are original, generated locally** — a deterministic script draws a distinct SVG illustration per property (colour palette + simple building/room shapes from the property id). Zero licence risk, no downloads, works offline, and the benchmark pool stays fixed. Team members may replace seeds with their **own** photos later. We will **not** download listing photos from any website.

## 13. Effort and the polish ladder

Doing every page at hero polish is **not affordable** next to the mandatory distributed-systems work (see `user-stories.md` 2). Therefore each page is built in three passes, stopping when time runs out:
1. **Functional** (works end to end, built with design-system components, correct states) — required.
2. **Responsive + accessible** (breakpoints, keyboard, axe clean) — required for hero pages.
3. **Polish** (animations, image carousel, mosaic gallery, drag-to-block calendar, micro-interactions) — hero pages only, after Core challenges have evidence.

## 14. Real-time UX rules
Status changes update in place with a 250 ms pill transition and a 1.5 s soft highlight (`FlashOnChange`); no modal alerts. Important events only (new offer, booking confirmed/declined) raise a single non-blocking `Toast`; everything else is silent but announced to screen readers through a polite `LiveRegion`. Reconnect shows `ConnectionBadge` ("Reconnecting…") and refetches state via REST. Respect `prefers-reduced-motion`.

## 15. Accessibility checklist (release gate)
Semantic landmarks (`header/nav/main/footer`), one `h1` per page, labelled inputs, visible focus ring on every interactive element, full keyboard operability (including date picker, slider, gallery, chips, tabs), modals/drawers trap focus and restore it, errors announced (`role="alert"` / `aria-describedby`), images have meaningful `alt`, colour never the only signal (icon + text on every status), contrast per 7.2, touch targets ≥ 44 px on mobile, reduced-motion respected. **Verification:** `@axe-core/playwright` on every hero page in CI + a keyboard-only Playwright script for search → detail → booking.

## 16. Added frontend libraries and why (your rule: justify new technology)

| Library | Why needed | Alternative considered |
|---|---|---|
| Radix UI primitives (`@radix-ui/react-dialog/popover/tabs/slider/toast…`) | Correct focus trapping, keyboard and ARIA behaviour for modals/drawers/popovers/sliders — hard to hand-build accessibly in days | Hand-rolled (slow, risky a11y); Headless UI (also fine) |
| `react-day-picker` | Accessible date-range picker | Custom calendar (time sink) |
| `lucide-react` | Original, permissively licensed icons (not Airbnb's) | SVGs hand-drawn (slow) |
| Recharts | Lightweight composable charts | Chart.js (canvas, less accessible), D3 (too low-level) |
| React Router, TanStack Query | Routing; server-state caching/retries/refetch-on-reconnect | Redux (overkill) |
| `@fontsource/inter` | Self-hosted font (works offline) | Google Fonts CDN (network dependency) |
| Vitest + Testing Library, Playwright, `@axe-core/playwright` | Component tests, real e2e on the running system, automated a11y | Cypress |

## 17. Brief → requirement mapping (new `REQ-UI-*`, see requirements.md 15)
Header + segmented search → REQ-UI-02 · Home/cards/filters → REQ-UI-03 · Property detail + sticky booking → REQ-UI-04 · Booking flow + status components → REQ-UI-05 · Dashboards look → REQ-UI-06 · Messaging inbox → REQ-UI-07 · AI debate + recommendation UI → REQ-UI-08 · Design system → REQ-UI-01 · Responsive → REQ-UI-09 · Accessibility → REQ-UI-10 · Originality → REQ-UI-11 · Real-time without refresh → REQ-UI-12.
