# Label files: who made them and how

The runner reads `reviewer_a.json`, `reviewer_b.json` and `adjudication.json`. Everything else here is history.

| File | Made by | When (UTC) | How, as stated by the person |
|---|---|---|---|
| `reviewer_a.json` | `PA` | 2026-12-06T23:09:29Z | Ranked by hand in the labeling tool (`evaluation/make_labeling_kit.py`), no AI, without seeing any other ranking. Unedited export. |
| `reviewer_b.json` | `shrusti` | 2026-11-30 | As committed in #187. |
| `adjudication.json` | `akanksha shukla` | 2026-12-06T23:52:13Z | Made by the adjudicator, from the sheet `evaluation/make_adjudication_sheet.py` (PA's and reviewer B's rankings side by side). Unedited export. |
| `superseded/reviewer_a_ai_assisted.json` | reviewer-a | 2026-11-30 | Replaced. Started from an AI-generated draft that a team member reviewed and edited (see its `labeling_method`). |
| `superseded/adjudication_2026-11-30_shrusti.json` | `shrusti` | 2026-11-30 | Replaced. The adjudicator was also reviewer B. |

The ordering the protocol asks for is in git: these files were committed before the runs that use them (`evaluation/README.md`).

## What can be said about the independence, and what cannot

- PA's rankings are very close to the superseded AI-assisted reviewer A: on average 8.9 of 10 listings are the same, 45 of 50 first
  choices are the same and 7 lists are identical. PA and reviewer B share 4.2 of 10 (A and B shared 4.3). That is what a careful
  person ranking by the stated limits would produce, and it is also what using an AI draft would produce; the files cannot tell the two
  apart. The pass is blind by construction (the tool held no other rankings), and the claim that no AI was used is PA's own.
- The adjudication is the adjudicator's own statement of a human judgment. Two things about the file are on record because a reader
  will see them: 35 of the 50 notes follow one wording ("PA included N non-compliant pick(s) (...) while shrusti included M ..."), and
  47 of the 50 relevant sets are a subset of "the listings in either reviewer's top ten that meet the request's stated limits"
  (26 are exactly that set). The adjudicator selected the top choice from PA's list in 48 requests and from reviewer B's in 27.
  The adjudicator also saw both reviewers' rankings, as an adjudicator must.
- Not independent: the adjudicator is a member of the project team, as are the reviewers. Benchmark numbers computed from these labels
  should say so.
