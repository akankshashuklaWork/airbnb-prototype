# B3 part 1: the benchmark pool in a MySQL of its own

The 50 benchmark requests are to run through the live system, so property-service has to search exactly the 200 properties of `evaluation/data/property_pool.json` with their `P-` ids. The dev MySQL cannot be used: it holds other listings in the same five cities (85 in San Jose on 2026-11-30), and search would mix them into the pools.

```sh
docker compose -p rental-benchmark -f evaluation/docker-compose.benchmark.yml up -d
cd services/ai-service && python -m app.harness.benchmark_seed
```

`evaluation/docker-compose.benchmark.yml` starts a second MySQL on port 3317 with its own volume and the same schema files as the dev MySQL. `app.harness.benchmark_seed` writes the 200 properties straight into its `property_db` (the create API cannot set ratings and review counts), with their prices, capacities, ratings, review counts and amenities, and one synthetic `property_features` document per property in MongoDB for the risk agent, derived from the property id as in `app.agents.seed_features`.

- It refuses a database that holds any property outside the pool, so it cannot write into the dev MySQL, and it never overwrites feature data that is not synthetic.
- `neighborhood` and `outdoor_access` have no column in `property_db`; they are written into the title and description, which no agent reads. `bedrooms` and `bathrooms` are not in the pool and are stored as 1; `cleaning_fee` is 0.
- `pet_friendly` is added to the amenity table of the benchmark MySQL only. The dev schema leaves it out on purpose for the R-13.12 change request.

## Checked on 2026-11-30 (UTC)

- `seed.txt`: seeding wrote 200 properties and 200 feature documents; the same command against the dev MySQL (port 3307) refused, because that database holds 288 other properties.
- The seeded `property_db` was compared field by field with the pool file: city, state, type, capacity, price, rating, review count and status for all 200 properties, and all 1167 amenity rows, with 0 differences. Seeding twice changed nothing.
- Property-service search on the seeded database returned only pool ids (40 for San Jose, 1 guest).
- `tests/test_benchmark_seed.py`: 6 tests. Seeding without the check for other properties made one fail.
- `b3-tests.txt`: 581 ai-service tests against a real MongoDB with none skipped. `b3-ruff.txt`: `ruff check .` passes.

# B3 part 2: running the 50 requests and scoring short lists

`app.harness.benchmark_run` sends the 50 prompts through the live stack and writes the four configuration files and `run-log.json`; `evaluation/README.md`, "How the four configurations rank this pool", has the commands and what each configuration is. This change does not contain the runs or the metrics: the evaluation protocol requires both label files and the adjudication to be committed first, and every run to start after the adjudication. Reviewer A's labels and the adjudication do not exist yet.

Since #165 the AI pool holds only properties that meet the guest's budget, required amenities and minimum rating. On this pool 33 of the 50 requests have fewer than ten such properties, and `evaluation/runner.py` refused every ranking shorter than ten, so it could not have scored the system on main. The runner now accepts 1 to 200 properties per ranking and counts the empty places as misses; the scoring itself was already hits divided by ten, and the rank of a top choice that is not returned was already the pool size plus one.

## Checked on 2026-11-30 (UTC), one laptop, full local stack, main including #165

- The parser's rules, on all 50 prompts with the stay appended, read the city, guests, budget, required amenities and dates exactly as the dataset's `constraints`, 50 of 50.
- A trial run of all 50 requests (Ollama not running, reflection on) wrote the four files and the log to a folder outside the repository: 50 of 50 debates reached `AWAITING_APPROVAL` with `CONSENSUS`, none with a missing agent, 0 errors, and 50 of 50 replays of the stored decision matched it. Every pool held exactly the request's full matches from the pool file (1 to 27). Debate latency was 176 ms at the median and 379 ms at most. The four files passed the runner's own checks. The trial rankings are not kept, because they were made before the labels.
- What the trial showed about the comparison: every pool property meets every filter, so the filter-count baseline is the search order, and all four configurations rank the same set. The auditor did not change a recommendation in any of the 50, and the matcher's reflection kept its ranking in all 50, because nothing over budget is left to remove.
- `b3-tests.txt`: 600 ai-service tests against a real MongoDB with none skipped, including 14 in `tests/test_benchmark_seed.py` and `tests/test_benchmark_run.py`, and 13 evaluation tests, including one for short lists. Each of these deliberate breaks made a test fail: budget checked with `<` instead of `<=`, the chair's decision left off the top of the debate ranking, seeding without the check for other properties, and the runner's old rule of at least ten.
- `b3-ruff.txt`: `ruff check .` passes.

## What is left

When Reviewer A's labels and the adjudication are committed: seed, start the stack, run `benchmark_run --output ../../evaluation/raw-runs --label reflection-on`, then `python -m evaluation.runner`, save the metrics table and the raw output, and explain every case where the debate does not beat the baseline.

## Results

The four configurations were run again after D1's adjudication (#187, 2026-11-30T16:52Z) and scored on 2026-11-30: `docs/evidence/S16/benchmark-final/README.md` has the metrics table, the human "ceiling" and every case where the debate does not beat the baseline (the first run, against a rule-based provisional adjudication, is in `benchmark-provisional/` and superseded). The labels behind the adjudication are not yet two independent human passes.
