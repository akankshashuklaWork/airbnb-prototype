#!/usr/bin/env bash
# Stop or start Redis on the EKS cluster (the search cache's only store). Used by tc15-cache.sh --redis-down.
#   bash scripts/demo/redis-ctl.sh stop|start
set -euo pipefail
export AWS_PROFILE="${AWS_PROFILE:-airbnb-prototype}"
k() { kubectl --context airbnb-prototype -n airbnb "$@"; }
case "${1:-}" in
  stop)  k scale deploy/redis --replicas=0 && k wait --for=delete pod -l app=redis --timeout=60s ;;
  start) k scale deploy/redis --replicas=1 && k rollout status deploy/redis --timeout=90s && sleep 15 ;;  # + time for the Service endpoint and the cache cool-down
  *) echo "usage: $0 stop|start" >&2; exit 2 ;;
esac
