# Demo rehearsal: brief section 11 flow, timed (2026-12-05)

Gap-analysis to-do #3, first part: the section 11 demonstration flow run once end to end on the demo seed, with times
and trace IDs. Not covered in this run (still open under #3): the 7.5.5 harness pieces (invalid response, delayed
agent, before-and-after metric, prohibited actions), the live consumer kill and restart, and the live double-booking case.

## Setup

- `main` at 8891cc0, local stack (`make up`, `make topics`, `make services-up`), frontend `npm run dev` on
  localhost:5173, demo data from `make seed-demo SEED_ARGS="--retire-test-listings"` (#200).
- Ollama not running: the parser waits its 8 s deadline for the model, then uses the deterministic rules.
- Accounts: seeded guest `demo-guest-grace`, seeded host `demo-host-maya-chen` (password in the creds file written by
  `make seed-demo`, outside the repo).
- Dates Dec 20 to 22, 2026 (Dec 15 to 17 is already booked on the Japantown condo by an earlier test).

## Run sheet

Times are Pacific (UTC in the logs and trace explorer is 8 hours ahead). Timings after step 2 come from the service logs.

| # | Step (brief section 11) | What to do | What the audience sees | Time | Trace / ID |
|---|---|---|---|---|---|
| 1 | Guest searches | Signed in as the guest, search San Jose, Dec 20 to 22, 2 guests. Open **Filters** and check it reads **Filters (5)**: max $250, Parking, Kitchen, rating 4.5+ | 4 stays, all rated 4.7 to 4.8, all under $250 | about 11:42 to 11:44 | - |
| 2 | AI request, debate over Kafka | Assistant, paste: `A stay in San Jose for 2 guests from Dec 20, 2026 to Dec 22, 2026, under $250 a night, with parking and a kitchen, rating 4.5+` | Plan with trace ID; parser, matcher, risk, value publish round 0; chair challenges all four (auditor included) in round 1; four "Keep the leader" votes in round 2; recommendation **Japantown condo with garage parking, 74% confident**, runner-up Willow Glen house | request 11:44:31.073; parsed +8.08 s; round 0 +8.09 s; challenges +8.13 s; votes +8.17 s; final result +8.32 s; explanation +28.35 s | AI trace `trace-0acbe4da-0661-4e88-8b51-2c57e6bb0d66`, task `task-ee887e09-8ea2-4235-add4-faa4f392aa97` |
| 3 | Guest approves | **Approve recommendation** | "View and book this place" button | 11:45:32.889 (+61.8 s) | same AI trace (`ai.results.approval`) |
| 4 | Guest books; Kafka carries it; worker checks availability and writes MySQL | **View and book this place**, check dates and guests, **Request to book** on the confirm page | "Waiting for your host", $409.60 ($168 x 2 + $40 cleaning + $33.60 service), reservation reference and trace ID | `booking.requested` 11:46:13.953; booking-worker processed 110 ms later (103.39 ms latency) | booking trace `trace-6eb524e2-b731-4cb0-8db7-3753f8f92e37`, `reservation-beaf6b60-1011-56f3-9cc3-7884ebd2ade4` |
| 5 | Host approves | Sign in as the host, **Host console**, **Requests waiting for you**, approve | Request turns "Approved" | `booking.approved` 11:47:53.880 | booking trace |
| 6 | Guest sees final status | Sign in as the guest, **Dashboard**, Upcoming | Japantown condo, Dec 20 to 22, "Approved" | about 11:49 | - |
| 7 | Dashboard shows the trace | `/ops/trace/<booking trace>` | 7 recorded steps: booking.requested, booking.pending, booking-worker, realtime-gateway, booking.approved, review-worker, with latencies | about 11:50 | booking trace |

From the AI request to the host's approval: 3 min 23 s, almost all of it people clicking. The debate itself takes about
0.25 s after parsing; the parser's 8 s wait for the model and the explainer's 20 s are the slow parts.

## Things to know before the live demo

- Without Ollama, the request must name the city after "in" and give dates with the year; the shorter wording in the
  brief ("San Jose, 2 guests, Dec 15 to Dec 17 ...") returns "No place to recommend".
- Search: the filters do not always stick on the first try (9 results until Filters (5) was checked); check the count
  before moving on.
- The booking confirm page is a separate step: "Request to book" on the property page opens it, and the second
  "Request to book" sends the request.
- The AI recommendation and the booking have two trace IDs: the AI trace runs from the request to the guest's
  approval, and the booking gets its own trace.
- Round 1 to 3 cards and "Why not" buttons still show raw property IDs; the explanation arrives about 20 s after the result.
- Dashboard captures (AI and host) for the same session: `docs/evidence/S12/dashboards-real-20261205/`.

## Files

`02-ai-recommendation.png`, `03-booking-requested.png`, `04-host-approved.png`, `05-guest-approved.png`,
`06-trace-explorer-booking.png`: screenshots of steps 2 to 7.
