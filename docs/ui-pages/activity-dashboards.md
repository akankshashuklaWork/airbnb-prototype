# Guest and host activity dashboards — page brief

Story US-08 · Requirements: REQ-GW-06, REQ-HW-06, REQ-ANL-04, REQ-ANL-05, REQ-UI-06 · Code: `frontend/src/dashboard/ActivityAnalytics.tsx` (guest sections on `/dashboard`, host section on `/host`), chart kit `frontend/src/ui/charts/`, tests `frontend/src/dashboard/analytics.test.tsx`, browser check `frontend/e2e/activity.e2e.mjs`. Backend: `services/analytics-service` (definitions in its README).

**Provenance:** US-08 was opened without a page brief (ui-spec 10). This brief was written from the code on 2026-11-29 and checked against the real-browser run saved in `docs/evidence/S12/us08-activity-browser-check.txt`, so the team can review it.

## 1 Purpose
Show a guest and a host their own activity: for guests, bookings by day, current reservation statuses, saved activity and recorded recommendation decisions; for hosts, occupancy, average price, cancellations, response time, a views-to-approvals funnel, revenue and review ratings. Missing data is shown as missing, not as zero.

## 2 Routes and data
* Guest: the "Recommendation activity" and "Analytics" sections of `/dashboard`; host: "Portfolio activity" on `/host`.
* `GET /analytics/guest/dashboard?guest_id=&days=` and `GET /analytics/host/dashboard?host_id=&days=` (in `docs/api-specification.md`). Self only: another account's id is refused before any data is read. The period is 7, 30 or 90 days, in UTC, including today.

## 3 Project-specific requirements
* **Missing is not zero.** A day with no recorded rating is a gap; no answered requests shows "No answered requests"; no listings shows "No current listings"; no recorded match scores shows "No observed match scores".
* **Definitions are on the page.** Each metric carries a one-line note (for example occupancy is confirmed nights divided by current listings times days; the views-to-requests ratio compares activity counts and may exceed 100%).
* **Recorded history only.** Saved and recommendation activity counts events recorded since logging began, and the page says earlier activity may be missing.
* **Refresh.** While the page is visible it requests again one second after each answer finishes (4.5 s deadline per request); a hidden tab stops and resumes on return. A failed request shows "Activity is unavailable" with the trace id and a retry button, and does not affect the other dashboard sections.
* **Charts have a table alternative** (REQ-UI-06) and the chart kit keeps gaps for missing values.

## 4 Component hierarchy
```
GuestActivity: section#recommendation-activity (h2, four metrics, assistant link)
             + section#analytics (h2, period select, note, [error + retry] | BarChartCard x3: bookings by day, current statuses, saved activity)
HostActivity:  section "Portfolio activity" (h2, period select, note, [error + retry] | seven metrics, FunnelCard, LineChartCard revenue, LineChartCard ratings)
```

## 5 Responsive behaviour
One column on a phone; two chart columns from `lg`. All six reservation statuses stay visible on mobile. The browser check passes at 1280 and 375 px with no overflow.

## 6 Accessibility
Labelled period select, `role="status"` loading text, headings that take focus from the section links, chart tables. axe-core (colour contrast included) reports no violations in the five captures.

## 7 Not done
Matcher metrics wait for the agents to record observations (US-26 onward); guest-wide review and task history needs a query contract. The refresh is polling, not a push.
