# Making the independent human labels (US-37, REQ-AI-22, R-7.16)

Why: reviewer A's file is AI-assisted (its `labeling_method` says so) and the adjudicator is reviewer B, so the benchmark
has one independent human pass, not two. This folder's tool lets one more person label the 50 requests by hand. **Only a
person can do this.** Rankings written by an AI tool, or copied from the existing files, would repeat the problem.

## Who and how

- One person who has **not seen** `evaluation/labels/`, `evaluation/raw-runs/`, `evaluation/results/` or the benchmark
  numbers, and who is not reviewer B. They work alone and use no AI tool.
- About 1 to 2 hours. Progress is saved in the browser, so they can stop and come back (same browser, same file).

## Steps for the person labelling

1. You will be given `labeling-tool.html`. Open it in Chrome or Safari. Nothing is uploaded; it works offline.
2. Type your name, tick the box that you are doing this yourself without an AI tool and have not seen anyone's rankings.
3. For each of the 50 requests, add exactly 10 listings and put them in order, best first. Hard asks come first: a listing
   within the budget, with enough room for the guests and every amenity the guest named, beats one that misses an ask.
   Then use the soft asks (neighbourhood, quiet, outdoor access, cheapest first) and the rating.
4. Click **Export reviewer file** when all 50 show 10 of 10. Send the downloaded `reviewer_c.json` back unchanged.

## Steps for the repository owner

1. Build the page and give it out: `python -m evaluation.make_labeling_kit --output labeling-tool.html`.
   The page holds the 50 prompts and the 200 listings only (checked by `evaluation/tests/test_labeling_kit.py`).
2. When `reviewer_c.json` comes back, check the labeler's name, that `labeled_at` is real, and that the file was not edited.
3. Commit it in a commit of its own, before any new run, as the new `evaluation/labels/reviewer_a.json`, keeping the old file as
   `evaluation/labels/superseded/reviewer_a_ai_assisted.json` and the labeler's id distinct from reviewer B's.
4. Redo the adjudication (`evaluation/templates/adjudication.template.json`) for the 50 requests, ideally by someone other than
   reviewer B, with a timestamp after both reviews. Commit it alone.
5. Rerun the three benchmark runs (they must start after the new adjudication timestamp), regenerate the metrics and cases,
   and update the tracker and the matrix (R-7.16 to R-7.24). Do not quote benchmark numbers until this is done.

## The adjudication sheet

After the two reviewers' files exist, the adjudicator uses a second one-file page:

```sh
python -m evaluation.make_adjudication_sheet --reviewer-1 evaluation/labels/incoming/reviewer_c.json \
    --reviewer-2 evaluation/labels/reviewer_b.json --output adjudication-sheet.html
```

It lists both reviewers' top tens with the listing facts and who chose what. The adjudicator ticks 1 to 10 relevant listings per
request, picks the top choice, and must write a note where the two reviewers differ. It exports `adjudication.json` with the
adjudicator's name and the time of the export, and refuses an export dated before the reviewers' files. It decides nothing itself.
