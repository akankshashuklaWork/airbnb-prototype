#!/usr/bin/env bash
# TC-15 on AWS EKS: Redis cache MISS -> HIT -> price change -> MISS with the NEW price -> HIT,
# then (with --redis-down) Redis stopped -> search still works (BYPASS) -> Redis back -> caching resumes.
#   bash scripts/demo/tc15-cache.sh               # cache part only, ~10 s
#   bash scripts/demo/tc15-cache.sh --redis-down  # plus Redis down/up (~40 s); needs kubectl access to the cluster
# Runs scripts/demo_cache.sh against the public URL: its own demo host and listing in a fresh city, deleted at the end.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
URL="${URL:-http://a3dddfeb9d97e410f9966c9282d766a4-1360890810.us-east-2.elb.amazonaws.com}"
export AWS_PROFILE="${AWS_PROFILE:-airbnb-prototype}"
export USER_API="$URL" API="$URL"
export REDIS_STOP="bash scripts/demo/redis-ctl.sh stop" REDIS_START="bash scripts/demo/redis-ctl.sh start"
exec bash scripts/demo_cache.sh "$@"
