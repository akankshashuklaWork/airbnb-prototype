# Search and booking JMeter runs on EKS (2026-12-07)

The repository's JMeter plans (`tests/performance/jmeter/search_load.jmx` with `validate_search.groovy`, and
`booking_request_load.jmx`) run against the AWS deployment. JMeter 5.6.3 runs in the pod `jmeter-load` (image
`eclipse-temurin:21-jre`) inside the EKS cluster `airbnb-prototype` (us-east-2), so the load generator and the system
under test are both on AWS. The target is the benchmark namespace `airbnb-bench`, which has its own Kafka, MySQL,
MongoDB and Redis and 20,000 `host-perf` listings. It never touches the demo namespace `airbnb`.

| Setting | Value |
|---|---|
| Image | `airbnb-prototype/backend:1ec87e7` (property-service, booking-service, booking-worker) |
| Replicas | 1 of each: `property-service`, `booking-service`, `booking-worker` |
| Nodes | `t3.xlarge` node group `workers`. `jmeter-load` and `property-service` ran on the same node |
| Redis cache | on (`REDIS_URL=redis://redis:6379/0`). A manual check before the run saw MISS, then HIT |
| Running at the same time | Ollama on its own node was still busy with earlier AI work, and no other load test was running |

## Results

The numbers come from `summary.csv`. Requests per second and the average are JMeter's own `summary =` line. The
percentiles are nearest-rank over every sample in `raw/*.jtl.gz`.

| Test | Users | Duration | Requests | Errors | Requests/s | Avg | p50 | p95 | p99 |
|---|---|---|---|---|---|---|---|---|---|
| Search, Redis cache (21:23 UTC) | 100 | 120 s | 17,179 | 0 | 142.0 | 667 ms | 606 ms | 910 ms | 2,091 ms |
| Booking request (21:27 UTC) | 25 | 60 s | 2,373 | 0 (all 202) | 39.4 | 602 ms | 600 ms | 748 ms | 825 ms |

**Search:** 17,000 HIT and 179 MISS, a 98.96% hit ratio. The validator (`-Jmode=cached`) passed every sample. Each of
the five search bodies returned one single answer digest across all its samples, so the cache always gave the same
answer as the first database read.

**Booking:** what the worker did, queried in the benchmark MySQL (`booking_db`) after the run:

| Result | Count |
|---|---|
| Reservations for `guest-perf-load` (before the run: 0) | 2,373, one per request, distinct ids |
| PENDING (nights held, waiting for the host) | 2,134 |
| REJECTED, all with reason `CAPACITY_EXCEEDED` in `reservation_status_history` | 239 |
| Pairs of PENDING reservations on the same listing with overlapping dates | 0 |
| Last reservation written | 21:34:30 UTC (first 21:27:29), about 5.5 per second with 1 worker |

## What it means

- At 100 users, search is limited by its single process. 100 users ÷ 142 per second ≈ 0.70 s, which matches the
  667 ms average: requests queue in one process even though 99% are cache hits. The laptop run of 2026-11-29 reached
  277.5 per second (`../jmeter-20261129/search-pass2/`). That machine and its network differ, so the two numbers are
  not a like-for-like comparison. More property-service replicas were not measured.
- Booking: the API accepted 39.4 per second while the one worker decided about 5.5 per second. Kafka held the
  backlog, and every request became exactly one reservation about 7 minutes after the start. No listing was double-booked.
- The limits: one run each, so there is no variance figure. One replica of each service. JMeter shared a node with
  property-service. No uncached or no-index search run was made on EKS, because the namespace has only the cached
  property-service.

## How it was run

The plans are copied into the pod with `kubectl -n airbnb-bench exec -i jmeter-load -- sh -c 'cat > /work/<file>'`, then:

```bash
# search
jmeter -n -t /work/search.jmx -l /work/search.jtl -j /work/search.log -Jhost=property-service -Jport=8002 \
  -Jthreads=100 -Jrampup=10 -Jduration=120 -Jmode=cached -Jvalidator=/work/validate.groovy \
  -Jsample_variables=cache,strategy,digest -Jbody1..body5=<the five bodies of cache_compare.workloads("2026-12-20")>
# booking (token: HS256 JWT for guest-perf-load, role guest, signed with the namespace's JWT_SECRET, 3 h expiry)
jmeter -n -t /work/booking.jmx -l /work/booking.jtl -j /work/booking.log -Jhost=booking-service -Jport=8003 \
  -Jthreads=25 -Jrampup=5 -Jduration=60 -Jthink_ms=0 -Jtoken=<token> -Jproperty_ids=/work/ids.csv  # property-perf-00001..05000
```

The dashboards were built on the laptop with `jmeter -g <file>.jtl -o <folder>`.

## Files

`summary.csv`; `dashboards/search_cached_100users/` and `dashboards/booking_25users/` (open `index.html`);
`raw/search.jtl.gz` and `raw/booking.jtl.gz` (every sample); `search-jmeter.log` and `booking-jmeter.log` (the booking
token is replaced with `<redacted>`).
