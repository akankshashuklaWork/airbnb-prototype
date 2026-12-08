# TC-15 Redis cache hit, miss, invalidation and Redis down, on the AWS EKS deployment, 2026-12-07 (US-15)

Command (repo root): `bash scripts/demo/tc15-cache.sh --redis-down`. It runs `scripts/demo_cache.sh` against the public
URL with its own demo host and a listing in a fresh city (deleted at the end), and stops/starts the Redis Deployment with
`scripts/demo/redis-ctl.sh`. Full output: `run.txt`.

| Step | X-Cache | Price | took |
|---|---|---|---|
| 1. First search | MISS | 120 | 7.6 ms |
| 2. Same search | HIT | 120 | 0.8 ms |
| 3. Host changes the price to 175 | | | |
| 4. Same search | MISS | **175** (new price, not stale) | 17.5 ms |
| 5. Again | HIT | 175 | 0.7 ms |
| 6–7. Redis stopped (replicas 0), two searches | BYPASS | 175 | 62.0 ms, 7.5 ms |
| 8. Redis started again, two searches | MISS, HIT | 175 | 8.8 ms, 1.9 ms |

Search stayed correct and available with Redis down; caching resumed once Redis was back. Redis was back to 1/1 Running
right after the run.
