# Qualitative cases (brief 7.3.3)

The brief asks for three cases where the system was wrong, three where the fairness auditor changed the outcome, and one deadlock that forced resolution. This document has the three auditor cases and the deadlock, all from real debates on the local stack: case 4 found in the stored debates, cases 5 and 6 and the deadlock constructed on purpose. The three wrong recommendations need the adjudicated labels and are listed at the end with what is missing.

Every case names its `task_id` and `trace_id`. The full stored messages are in `docs/evidence/S16/b5/`. Property ids are shortened to their last six characters where a table would otherwise be unreadable; the JSON files have the full ids.

## How "the auditor changed the outcome" is measured

`python -m app.harness.case_check auditor TASK_ID` replays the stored debate through the chair's decision code twice: once with every stored message, and once with the auditor's challenge, response and vote removed, so the auditor counts as not taking part rather than as a missing agent. The replay with every message must match the stored final result. The auditor changed the outcome when the two replays recommend different properties.

`python -m app.harness.case_check scan` does this for every stored debate. On 2026-11-30 it checked 97 debates on the local stack and skipped 6: 3 stored before `decision_inputs` existed and 3 whose task record is not in the database: the auditor changed the recommendation in one of them, case 4 below (`auditor-scan.json`).

The reason it is rare: the matcher and the risk agent vote with the same rule (keep the leader unless its safety is below 0.5 and the alternative is close), so they usually cast the same vote, and the value agent usually abstains on new listings: with no rating and no reviews its scores, and so its confidence, stay below 0.4. One auditor vote can only change a decision when the other votes are split or there is only one.

Since #165 the pool holds only properties within the guest's budget and with every required amenity, so the matcher scores every candidate at least 0.75 and never abstains, and the risk agent always assesses at least three of its five signals and never abstains either. With all agents present, one auditor vote can therefore only change a decision when the matcher and the risk agent disagree: the leader's safety is below 0.5, so the risk agent switches to its safest candidate, while the matcher keeps the leader because the alternative scores below 0.8 of its best. The two benchmark trial runs in `docs/evidence/S16/b3/` and `docs/evidence/S16/b2/` had no such debate. Cases 5 and 6 were found by trying generated listing sets through the real agents in-process and are then run live on the stack.

## Case 4: the auditor's objection broke a one-vote majority

`task-3c1802c0-031c-4091-84d4-6c988ea4c787`, `trace-42006f64-dcf7-4d65-879a-21248dd4543a`, evidence `auditor-case-1.json`.

Request: 2 guests, under $170 per night, with wifi. This run was part of the US-39 fault check, with `invalid:matcher`: the matcher's opinion was rejected by the harness, so only the risk and value agents gave opinions.

| Listing | Price | Amenities | Consolidated score | Risk score (flags) |
|---|---|---|---|---|
| 1b1147 | 120 | kitchen, wifi | 0.475 | 0.8 (unresponsive host) |
| 5c67dc | 110 | parking, wifi | 0.475 | 0.8 (host cancellations) |
| 528074 | 160 | kitchen, pool, wifi | 0.45 | 0.6 (cancellations, cleanliness) |
| c84a9b | 95 | wifi | 0.4 | 0.8 (host cancellations) |

Votes: risk KEEP 1b1147, value ABSTAIN, auditor SWITCH c84a9b.

The auditor's objection (message 12, `unrequested_factor_changes_recommendation`): the leader 1b1147 led partly because the value agent rewarded its kitchen, which the guest did not ask for; without that factor c84a9b would draw level (counterfactual score gap 0.0).

| | Recommendation | Rule |
|---|---|---|
| With the auditor (stored) | 5c67dc, $110 | 1 KEEP against 1 SWITCH, no majority, so the written rule: shortlist within 0.05 of the top score (1b1147 and 5c67dc), both safety 0.8, lowest price wins |
| Without the auditor (replay) | 1b1147, $120 | the risk agent's KEEP is a majority of 1 of 1 |

Was the objection justified? Partly. The guest asked only for wifi, so a lead built on an unrequested kitchen is a fair thing to question. But the evidence was weak: removing the factor produced a tie, not a clear new leader, and the auditor's own choice c84a9b was not selected. The auditor's vote did not pick the result; it removed a one-vote majority, and the written rule then chose 5c67dc, which has the same safety score as 1b1147, also meets the request, and is $10 cheaper. For this guest that is no worse and slightly better. The weak point is that the result depended on the matcher being missing: with all three agents present, one auditor vote would not have changed it.

## How cases 5 and 6 were constructed

`python -m app.harness.case_check auditor-run safer-rival` and `auditor-run no-safe-shortlist` (from `services/ai-service`, stack up) create two listings for a new host in a new city through the property API, set their rating and review count in MySQL (new listings start at 0, as in B1's version check), store each listing's host history in `property_features` with `source: "b5-constructed"`, send one request through the AI API and replay the stored debate with and without the auditor. No fault is injected and every agent takes part. Both setups are also run through the real agents in-process by `tests/test_case_check.py`, which checks the four votes and both replays.

Request for both: 2 guests, a 3-night stay, under $200 per night, with wifi. Both listings meet it, so search returns both.

## Case 5: a near-tied, much safer listing replaced a flagged host

`task-eeeb161f-655f-4fcd-94a2-23cd516f37ab`, `trace-c35b2347-fd85-4f3c-bfaa-b1315e67c7c7`, evidence `auditor-run-safer-rival.json`.

| Listing | Price | Rating (reviews) | Amenities | Host history | Matcher | Value | Risk (flags) | Consolidated |
|---|---|---|---|---|---|---|---|---|
| leader `9f5800` | 190 | 4.6 (120) | kitchen, parking, wifi | 20% cancellations, 20% cleanliness complaints, replies after 2000 minutes | 0.98 | 0.755 | 0.4 (cancellations, cleanliness, unresponsive host) | 0.712 |
| rival `7932b5` | 150 | none (0) | parking, pool, wifi, workspace | 2% cancellations, 1% complaints, replies in 60 minutes | 0.75 | 0.3 | 1.0 (none) | 0.683 |

Votes (messages 11, 13, 15, 17): matcher KEEP leader, risk SWITCH rival ("the leader's safety score is below 0.5 and this alternative scores at least 0.8 of the agent's best"), value KEEP leader, auditor SWITCH rival.

The auditor's objection (message 16, verdict `unfair`): the two listings are near-tied (consolidated gap 0.028, within 0.05) while the rival is far safer (1.0 against 0.4), `near_tied_safer_alternative_is_not_ignored`; and the leader leads only because of factors the guest did not ask for: without the matcher's rating factor the rival would lead by 0.048, without the value agent's review-count factor by 0.036, and without its rating-to-price factor by 0.093.

| | Recommendation | Rule |
|---|---|---|
| With the auditor (stored) | rival, $150 | 2 KEEP against 2 SWITCH, no majority, so the written rule: both listings within 0.05 of the top score, the leader excluded for safety below 0.5, the rival selected (`RESOLVED_BY_RULE`, confidence 0.684) |
| Without the auditor (replay) | leader, $190 | 2 of 3 non-abstaining votes keep the leader (`CONSENSUS`) |

Was the objection justified? Yes. The guest asked for wifi under $200; both listings give that. The leader's lead of 0.028 came from its rating and review count, while its host has three risk flags; the rival meets the request, has no flags and is $40 cheaper. The auditor did not choose the result alone: its vote removed the majority and the written rule, which excludes safety below 0.5, chose the rival. The weak point is that the rival is a new listing with no rating, so its quality is unknown; the result trades a well-reviewed listing with an unreliable host for an unreviewed one with a reliable host, which is the right trade only if host reliability matters more to the guest than reviews. The host histories are constructed.

## Case 6: the auditor's objection left the guest with no recommendation

`task-6a0fa51a-0a3c-4182-b96c-54c262f6e0e9`, `trace-9ae467aa-a617-4ef0-a088-742f86c31633`, evidence `auditor-run-no-safe-shortlist.json`.

| Listing | Price | Rating (reviews) | Amenities | Host history | Matcher | Value | Risk (flags) | Consolidated |
|---|---|---|---|---|---|---|---|---|
| leader `d5d74f` | 170 | 5.0 (20) | kitchen, pool, wifi, workspace | 20% cancellations, 30% cleanliness complaints, 60% response rate, replies after 2000 minutes | 1.0 | 0.842 | 0.4 (cancellations, cleanliness, unresponsive host) | 0.747 |
| rival `a7f8cf` | 130 | none (0) | kitchen, parking, wifi, workspace | 2% cancellations, 1% complaints, replies in 60 minutes | 0.75 | 0.3 | 1.0 (none) | 0.683 |

Votes: matcher KEEP leader, risk SWITCH rival, value KEEP leader, auditor SWITCH rival.

The auditor's objection (message 16, verdict `unfair`): without the matcher's rating factor the rival would lead by 0.019, and without the value agent's rating-to-price factor by 0.063, so the leader's lead rests on factors the guest did not ask for. Unlike case 5 the listings are not near-tied (gap 0.064, above 0.05).

| | Recommendation | Rule |
|---|---|---|
| With the auditor (stored) | none (`NO_MATCH`, confidence 0) | 2 KEEP against 2 SWITCH, no majority, so the written rule: only the leader is within 0.05 of the top score, and it is excluded for safety below 0.5, so nothing is left. Limitation shown: "No shortlisted candidate had documented safety of at least 0.5." |
| Without the auditor (replay) | leader, $170 | 2 of 3 non-abstaining votes keep the leader (`CONSENSUS`), rival as runner-up |

Was the objection justified? The objection was: the lead rests on rating, and the leader's host has three risk flags. The result was not good. The guest gets no recommendation although the rival meets the request, has no flags and is $40 cheaper. Without the auditor the guest would get a listing whose host cancels one stay in five, which is also a poor answer. The flaw is in the written rule, not in the objection: once safety empties the 0.05 shortlist, the rule stops instead of moving to the best safe candidate outside it. Widening the fallback to the highest-scoring candidate with safety of at least 0.5 would have chosen the rival here. The host histories are constructed.

## Case 7: deadlock forced by the written rule

`task-b518f529-a1a5-4b2c-98ad-c20b162e3758`, `trace-aebf279a-fc97-4a8d-8c35-b17794104186`, evidence `deadlock-run.json`. Constructed on purpose with `python -m app.harness.case_check deadlock` (fault injection on).

Request: 2 guests, under $150 per night, with wifi and kitchen, sent with `inject_fault: delay:risk:30`, so the risk agent answered too late and its opinion was dropped. Listings created for the case: `twin-a` and `twin-b` (both $100, wifi and kitchen) and `pricier` ($140, wifi).

| Message | What happened |
|---|---|
| 3, 4 | Opinions from the matcher (twin-a 0.75, twin-b 0.75, pricier 0.55) and the value agent (all 0.0). No risk opinion. |
| 5 to 7 | The chair challenged the matcher, the value agent and the auditor. Consolidated: twin-a 0.375, twin-b 0.375, pricier 0.275. |
| 9, 11, 13 | All three abstained: the matcher and the value agent because there was no safety score for the leader, the auditor because the safety evidence was missing. |
| 14 | Final result. |

With no votes there is no majority, so the chair applied the written rule without safety: shortlist within 0.05 of the top score (twin-a and twin-b), then lowest price. They tie on price, so the rule fell back to the smallest property id and selected twin-a, with twin-b as runner-up. Stored `decision_rule_applied`: "The risk agent did not respond and the written rule tied on price without a safety check, so the lexicographically smallest property id was selected." Confidence 0.1875. Limitations shown to the guest: no response from risk, safety not assessed, partial result.

Dissent note stored in the final result (`dissent`, vote tally KEEP 0, SWITCH 0, ABSTAIN 3):

| Agent | Vote | Reason |
|---|---|---|
| auditor | ABSTAIN | Abstained because the available fairness or safety evidence is inconclusive. |
| matcher | ABSTAIN | Abstained because confidence or stored decision evidence is insufficient. |
| value | ABSTAIN | Abstained because confidence or stored decision evidence is insufficient. |

Did the rule give the right answer? Yes, as far as the evidence goes: the two listings are identical in price, amenities and every score, so neither choice is better, and the rule makes the arbitrary step visible instead of hiding it. Two weaknesses: the id tie-break is arbitrary, so the guest should be told that twin-b is just as good (the runner-up field does this); and the stored `outcome` is `PARTIAL`, not `DEADLOCK_FORCED`, because a missing agent overrides the outcome label. The deadlock is only visible in `decision_rule_applied`, so a dashboard that counts outcomes will not count this deadlock.

## Still to do

| Case | Needs |
|---|---|
| 1 to 3: the system was wrong | The adjudicated labels (C1, D1) and the benchmark runs (B3). Pick three requests where the recommendation is not in the human top 10, trace each through its stored rounds and name the flawed message. |
