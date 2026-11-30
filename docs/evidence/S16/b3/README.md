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

The runs themselves come in part 2.
