#!/usr/bin/env bash
# US-15 live demo (project spec 13.9): cache MISS -> HIT -> host changes the price -> MISS with the NEW price -> HIT.
# Optional second part: Redis stopped -> search still works (BYPASS) -> Redis back -> caching resumes.
#
#   make up && make topics && make services-up
#   scripts/demo_cache.sh                 # the cache part, about 10 seconds
#   scripts/demo_cache.sh --redis-down    # plus the Redis-down part (stops and restarts the rental-redis container)
#
# Uses its own demo host and a fresh city, so nothing else in the database is touched; the listing is deleted at the end.
set -euo pipefail

USER_API="${USER_API:-http://127.0.0.1:8001}"
API="${API:-http://127.0.0.1:8002}"
EMAIL="${DEMO_HOST_EMAIL:-demo-host@example.test}"
PASSWORD="${DEMO_HOST_PASSWORD:-DemoHost-12345}"
REDIS_STOP="${REDIS_STOP:-docker stop rental-redis}"
REDIS_START="${REDIS_START:-docker start rental-redis}"
CITY="Demo City $(date +%H%M%S)"

field() { python3 -c "import sys, json; d = json.load(sys.stdin); print($1)"; }
step() { printf '\n\033[1m%s\033[0m\n' "$1"; }

search() {
  local body
  body=$(curl -s -D /tmp/demo_cache_headers -X POST "$API/properties/search" -H 'content-type: application/json' \
    -d "{\"city\": \"$CITY\"}")
  printf '  X-Cache: %-6s  ' "$(grep -i '^x-cache:' /tmp/demo_cache_headers | tr -d '\r' | cut -d' ' -f2)"
  echo "$body" | field '"price: %s   meta.cache: %s   took: %s ms" % ([r["nightly_price"] for r in d["data"]], d["meta"]["cache"], d["meta"]["took_ms"])'
}

if [ -z "${DEMO_TOKEN:-}" ]; then
  curl -s -o /dev/null -X POST "$USER_API/hosts/create" -H 'content-type: application/json' \
    -d "{\"name\": \"Demo Host\", \"email\": \"$EMAIL\", \"password\": \"$PASSWORD\"}" || true  # already exists: fine
  DEMO_TOKEN=$(curl -s -X POST "$USER_API/auth/login" -H 'content-type: application/json' \
    -d "{\"email\": \"$EMAIL\", \"password\": \"$PASSWORD\", \"role\": \"host\"}" | field 'd["data"]["token"]')
fi
AUTH="Authorization: Bearer $DEMO_TOKEN"

PID=$(curl -s -X POST "$API/properties/create" -H 'content-type: application/json' -H "$AUTH" \
  -d "{\"title\": \"Demo loft\", \"description\": \"Cache demo listing\", \"property_type\": \"LOFT\",
       \"address_line\": \"1 Demo St\", \"city\": \"$CITY\", \"state\": \"CA\", \"capacity\": 2, \"bedrooms\": 1,
       \"bathrooms\": 1, \"nightly_price\": 120, \"status\": \"ACTIVE\"}" | field 'd["data"]["property_id"]')
trap 'curl -s -o /dev/null -X POST "$API/properties/delete" -H "content-type: application/json" -H "$AUTH" -d "{\"property_id\": \"$PID\"}"' EXIT
echo "Demo listing $PID in \"$CITY\" at \$120 a night"
echo "  waiting 2 s for the cache-invalidator worker to apply the listing event"; sleep 2

step "1. First search: not cached yet"; search
step "2. Same search again: served from Redis"; search
step "3. Host changes the price to \$175 (the service bumps the city's cache version right after the commit)"
curl -s -o /dev/null -X POST "$API/properties/update" -H 'content-type: application/json' -H "$AUTH" \
  -d "{\"property_id\": \"$PID\", \"nightly_price\": 175}"
echo "  updated; waiting 2 s for the cache-invalidator worker to apply the update event"; sleep 2
step "4. Same search: the old entry is unreachable, so it reads MySQL and shows the NEW price"; search
step "5. Again: cached with the new price"; search

if [ "${1:-}" = "--redis-down" ]; then
  step "6. Stop Redis"; $REDIS_STOP >/dev/null && echo "  stopped"
  step "7. Search with Redis down: still 200 and correct, straight from MySQL"; search; search
  step "8. Start Redis again (caching resumes after a 5 s pause)"; $REDIS_START >/dev/null && echo "  started"; sleep 6
  search; search
fi
echo
