# Requests without exact dates, and the short ways of writing them (brief 7.1, section 11)

Checked on 2026-12-05 on one laptop: the full stack against the isolated benchmark databases (the 200-property pool, MySQL 3317, MongoDB `rental_benchmark`), Ollama not running so the parser used its rules.

## The problem

The brief's own example request has no dates ("a two-night stay in San Jose for two people, under $250 per night, with parking and a kitchen"). The chair re-checks availability only when there are dates, and treated "not checked" as "nothing available", so the debate always ended `NO_MATCH` with the rule "No candidate remained available after the stay-date re-check". The short form "San Jose, 2 guests, Dec 15 to Dec 17, ..." lost the city and asked for the year.

## What changed

- Without dates the chair keeps every candidate and recommends one; the result records `availability_checked: false`, keeps the limitation "Availability could not be rechecked because valid stay dates are missing.", plan step 6 is skipped with its reason, and the task shows a warning to add dates before booking. Booking still needs dates and checks availability.
- Dates written without a year take the next such dates, with a warning saying which year was assumed. Backwards or longer than 30 nights is still refused.
- "City, 2 guests, ..." reads the leading city. "two-night" is read as two nights. A price that is not per night ("under $250") is reported instead of being dropped silently.

## Evidence

| File | What it is |
|---|---|
| `live-before-main.json` | both requests through `main`: `NO_MATCH` for the brief's example; no city and no result for the short form |
| `live-after-branch.json` | the same two requests with the change: both end `CONSENSUS` with a recommendation; warnings and limitations as above |
| `probe.py` | the script that produced both files (run from `services/ai-service` with the stack up) |
| `live-ollama-run1.json`, `live-ollama-run2.json` | five requests with Ollama running |
| `browser-*.jpg` | browser screenshots |
| `ai-service-tests.txt` | the new tests (`tests/test_dateless_requests.py`), the whole ai-service suite and ruff |

## With Ollama running (qwen3:8b, parser deadline 8 s)

Same stack with `ollama serve` and the model warmed first (`live-ollama-run1.json`, `live-ollama-run2.json`). Five requests: all five ended `CONSENSUS`, with city, dates, price and amenities as expected, and the same warnings for missing dates, the assumed year and a price without "per night". The model answered inside the deadline for 2 of the 5 (1.9 s and 3.4 s); the other 3 hit the 8 s deadline (parser step about 8.02 s) and used the rules, shown as "AI parsing was unavailable". So with the model on, a request often waits 8 s and then runs on the rules.

## In the browser

The brief's example typed into the assistant on `localhost:5173` (frontend identical to this branch), signed in as a throwaway local guest, Ollama on:

- the task page shows "No stay dates were given, so availability is not checked. Add check-in and check-out dates before booking.", plan step 6 "Verify availability again" as Skipped, a recommendation with the limitation "Availability could not be rechecked because valid stay dates are missing.", and the generated explanation repeating that limitation (`browser-recommendation.jpg` shows the votes and the recommendation);
- after Approve the page offers "View this place and choose dates"; on the property page "Request to book" stays disabled with "Choose your dates to check availability." (`browser-property-needs-dates.jpg`);
- no errors in the browser console.

Seen on that page and not changed here: empty "property types" and "soft preferences" labels; "No such host" on the property page, because the benchmark pool's hosts are not real accounts.

## Limits

- A price without "per night" is still not applied; the guest is told.
- Existing behaviour not changed here: a phrase such as "in need" can still be read as a city.
