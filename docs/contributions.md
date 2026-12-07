# Contributions

One row per vertical slice: who owned it and the main pull requests that delivered it. Built from the git history
on `main` (2026-11-29); each owner confirms their own rows. Pull request numbers link to
`https://github.com/akankshashuklaWork/airbnb-prototype/pull/<number>`.

Team: Akanksha Shukla, Kshitija Shinde, Pragnaya Priyadarshini, Pragya Apoorva, Shrusti Shetty.

## Core slices

| Slice | Stories | Owner | Also contributed | Key pull requests |
|---|---|---|---|---|
| S0 Walking skeleton | US-09, US-18 | Akanksha Shukla | Pragnaya Priyadarshini | initial S0 commit, #7 |
| S1 Profiles and frontend shell | US-01, US-02, US-03 | Pragnaya Priyadarshini | Kshitija Shinde (profile edit) | #8, #13, #14, #27, #28, #132 |
| S2 Listings and outbox | US-11, US-14, US-06 | Shrusti Shetty | Kshitija Shinde (host listings page, saved page) | #19, #20, #21, #22, #62, #73, #133, #130 |
| S3 Search | US-12, US-42 | Shrusti Shetty (search API), Pragnaya Priyadarshini (search bar) | | #23, #26, #46, #47, #48, #54, #55, #56 |
| S4 Redis cache and performance | US-15, US-16 | Shrusti Shetty | Pragya Apoorva (benchmarks), Akanksha Shukla (JMeter), Pragnaya Priyadarshini (perf pipeline, report) | #86, #91, #108, #106, #109, #110, #53, #57, #58 |
| S5 Availability | US-13 | Shrusti Shetty | | #24, #25 |
| S6 to S9 Booking, double-booking, consumer recovery | US-19, US-20, US-21, US-22, US-45 | Akanksha Shukla | Pragya Apoorva (booking flow, host console), Kshitija Shinde (guest cancel) | #63 to #70, #72, #76, #77, #78, #83, #89, #90, #71, #74, #131 |
| S10 Messaging | US-04 | Pragya Apoorva | | #87 |
| S11 Reviews | US-05 | Pragya Apoorva | Akanksha Shukla | #103, #113 |
| S12 Analytics and dashboards | US-07, US-08, US-24, US-51 | Pragnaya Priyadarshini | Pragya Apoorva (US-08), Shrusti Shetty (US-51 charts), Kshitija Shinde (top, funnel, geo; ops pages), Akanksha Shukla (AI dashboard UI) | #31 to #35, #45, #104, #59, #60, #128, #129, #138 |
| S13 AI parse and match | US-25, US-26, US-27, US-37 | Kshitija Shinde | Akanksha Shukla (risk agent) | #82, #98, #99, #81 |
| S14 Debate | US-28, US-29, US-31, US-35, US-49, US-50 | Kshitija Shinde | Akanksha Shukla (explainer) | #80, #95, #97, #111, #112, #118, #119 |
| S15 Approval and trace UI | US-33 and related | Pragnaya Priyadarshini | Shrusti Shetty (approval study, D9) | #36 to #40, #49, #50, #51 |
| S16 Harness, timeouts, semantic cache | US-34, US-39 | Pragnaya Priyadarshini | Kshitija Shinde (US-39) | #41 to #44, #121, #142 |

## Extensions

| Extension | Owner | Key pull requests |
|---|---|---|
| E1 Waitlist with auto-offer (US-10) | Akanksha Shukla | #101, #107 |
| E2 "Why not this property?" (US-32) | Kshitija Shinde | #120 |

## Evaluation labels (US-37)

| Part | Person | Key pull requests |
|---|---|---|
| Second reviewer: independent human pass over the 50 requests (`reviewer_a.json`, id `PA`, 2026-12-06) | Pragya Apoorva | #222, #223 |
| Reviewer B (`reviewer_b.json`) | Shrusti Shetty | #187 |
| Adjudication (`adjudication.json`, 2026-12-06), labeling tool, benchmark rerun against these labels | Akanksha Shukla | #221, #223 |

Who made each label file and how is in `evaluation/labels/README.md`.

## User interface and property detail

| Area | Stories | Owner | Key pull requests |
|---|---|---|---|
| Home search and property detail | US-43, US-44, US-17 | Kshitija Shinde, Pragya Apoorva (US-17) | #92, #93, #105, #114 |
| Guest dashboard | US-46 | Pragya Apoorva, Akanksha Shukla | #102, #116, #122 |
| Visual polish across pages | | Akanksha Shukla | #123, #124, #127, #134 to #137, #141 |

## Repository, CI and documentation

| Area | Owner | Key pull requests |
|---|---|---|
| CI and service tests | Akanksha Shukla | #66, #139 |
| Tracker and documentation syncs | Akanksha Shukla | #61, #75, #79, #84, #85, #88, #94 |
| Story tracker statuses | Pragya Apoorva | #117 |
| Comment and code cleanup | Pragnaya Priyadarshini, Akanksha Shukla | #115, #125, #126 |

## Commit counts on main (non-merge, 2026-11-29)

| Git author | Person | Commits |
|---|---|---|
| Akanksha Shukla | Akanksha Shukla | 94 |
| Pragnaya | Pragnaya Priyadarshini | 56 |
| ishuapurva1996 | Pragya Apoorva | 28 |
| Kshitija Shinde | Kshitija Shinde | 22 |
| shrustishetty-2401 | Shrusti Shetty | 19 |

Counts measure commits, not effort: some people squash work into fewer, larger commits.
