#!/usr/bin/env bash
# Start / stop the application processes on this machine, one command (the databases and Kafka come from `make up`).
#
#   scripts/run_services.sh up        user-service :8001, property-service :8002, booking-service :8003,
#                                     messaging :8004, reviews :8005, analytics :8006, ai-service :8007, gateway :8008,
#                                     event-logger, booking-worker, booking-relay, property-relay (publishes property.updated and
#                                     availability.updated: without it nothing live about nights ever reaches Kafka),
#                                     property-rating-updater, review-reservation-facts,
#                                     cache-invalidator (search-cache safety net, US-15), user-counter (saved count, US-06),
#                                     AI parser/matcher/value/risk/auditor/chair/explainer workers, recorder, watchdog and
#                                     the feature builder (host and review signals for the risk agent, from booking and review events)
#                                     (safe to run twice: running ones are kept)
#   scripts/run_services.sh status    which are running
#   scripts/run_services.sh logs [x]  follow every log (or just service x)
#   scripts/run_services.sh down      stop them all gracefully (SIGTERM: the worker finishes its message and commits first)
#
# Why a script and not docker compose: the services are started the same way the tests start them (python -m ...), so what
# you see in the demo is what the tests proved. PIDs and logs live in .run/ (git-ignored).
set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
RUN_DIR="$ROOT/.run"
PY="${PY:-$ROOT/.venv/bin/python}"
case "$PY" in /*) ;; *) PY="$ROOT/$PY" ;; esac   # make passes a relative path; we cd into service folders, so make it absolute

if [ -f .env ]; then set -a; . ./.env; set +a; fi
export JWT_SECRET="${JWT_SECRET:-change-me-dev-only}"
export KAFKA_BOOTSTRAP="${KAFKA_BOOTSTRAP:-localhost:9092}"
export MYSQL_HOST="${MYSQL_HOST:-127.0.0.1}"
export MYSQL_PORT="${MYSQL_PORT:-3307}"
export PROPERTY_SERVICE_URL="${PROPERTY_SERVICE_URL:-http://127.0.0.1:8002}"
export REVIEW_URL="${REVIEW_URL:-http://127.0.0.1:8005}"
export BOOKING_BASE_URL="${BOOKING_BASE_URL:-http://127.0.0.1:8003}"
export PROPERTY_BASE_URL="${PROPERTY_BASE_URL:-http://127.0.0.1:8002}"
if [ -z "${MONGO_URL:-}" ]; then
  if [ -n "${MONGO_URI:-}" ]; then
    export MONGO_URL="$MONGO_URI"
  else
    export MONGO_URL="mongodb://127.0.0.1:${MONGO_PORT:-27017}"
  fi
fi
export STEP_LOG_MONGO="${STEP_LOG_MONGO:-1}"
export PYTHONPATH="$ROOT/shared/event-contracts/src:$ROOT/shared/platform/src:$ROOT/shared/api-contract/src"

# name | folder | command (after the interpreter) | health URL ('-' = no HTTP port)
SERVICES="
user-service|services/user-service|-m uvicorn app.main:app --port 8001 --log-level warning|http://127.0.0.1:8001/health
property-service|services/property-service|-m uvicorn app.main:app --port 8002 --log-level warning|http://127.0.0.1:8002/health
booking-service|services/booking-service|-m uvicorn app.main:app --port 8003 --log-level warning|http://127.0.0.1:8003/health
messaging-service|services/messaging-service|-m uvicorn app.main:create_messaging_app --factory --port 8004 --log-level warning|http://127.0.0.1:8004/ready
analytics-service|services/analytics-service|-m uvicorn app.main:create_analytics_app --factory --port 8006 --log-level warning|http://127.0.0.1:8006/ready
event-logger|services/analytics-service|-m app.logger.run|-
review-service|services/review-service|-m uvicorn app.main:create_review_app --factory --port 8005 --log-level warning|http://127.0.0.1:8005/ready
property-rating-updater|workers/property-worker|property_rating.py|-
review-reservation-facts|workers/review-worker|reservation_facts.py|-
booking-worker|services/booking-service|-m app.worker.run|-
booking-worker-2|services/booking-service|-m app.worker.run|-
booking-worker-3|services/booking-service|-m app.worker.run|-
waitlist-worker|services/booking-service|-m app.worker.waitlist_run|-
booking-ai-approvals|services/booking-service|-m app.worker.ai_approvals_run|-
booking-relay|services/booking-service|-m app.worker.relay|-
property-relay|workers/property-worker|outbox_relay.py|-
cache-invalidator|workers/property-worker|cache_invalidator.py|-
user-counter|workers/user-worker|user_counter.py|-
realtime-gateway|services/realtime-gateway|-m uvicorn app.main:create_gateway_app --factory --port 8008 --log-level warning|http://127.0.0.1:8008/health
ai-service|services/ai-service|-m uvicorn app.main:create_ai_app --factory --port 8007 --log-level warning|http://127.0.0.1:8007/health
ai-recorder|services/ai-service|-m app.recorder.run|-
ai-features|services/ai-service|-m app.features.run|-
ai-watchdog|services/ai-service|-m app.harness.watchdog|-
agent-parser|services/ai-service|-m app.agents.run_parser|-
agent-matcher|services/ai-service|-m app.agents.run_matcher|-
agent-value|services/ai-service|-m app.agents.run_value|-
agent-risk|services/ai-service|-m app.agents.run_risk|-
agent-auditor|services/ai-service|-m app.agents.run_auditor|-
agent-chair|services/ai-service|-m app.agents.run_chair|-
agent-explainer|services/ai-service|-m app.agents.run_explainer|-
"

each() { echo "$SERVICES" | grep -v '^$'; }

is_running() { # $1 = name
  local pid
  [ -f "$RUN_DIR/$1.pid" ] || return 1
  pid="$(cat "$RUN_DIR/$1.pid")"
  kill -0 "$pid" 2>/dev/null
}

preflight() {
  [ -x "$PY" ] || { echo "No $PY: run 'make venv' first." >&2; return 1; }
  "$PY" - <<'EOF' || return 1
import os, socket, sys
from urllib.parse import urlparse
def reachable(host, port):
    try:
        socket.create_connection((host, int(port)), timeout=2).close()
        return True
    except OSError:
        return False
mysql = (os.environ["MYSQL_HOST"], os.environ["MYSQL_PORT"])
kafka = os.environ["KAFKA_BOOTSTRAP"].split(",")[0].rsplit(":", 1)
problems = []
if not reachable(*mysql):
    problems.append(f"MySQL is not reachable on {mysql[0]}:{mysql[1]}")
if not reachable(kafka[0], kafka[1]):
    problems.append(f"Kafka is not reachable on {kafka[0]}:{kafka[1]}")
mongo = urlparse(os.environ["MONGO_URL"])
if not mongo.hostname or not reachable(mongo.hostname, mongo.port or 27017):
    problems.append("MongoDB is not reachable at MONGO_URL")
if problems:
    print("; ".join(problems) + ". Run 'make up && make topics' first.", file=sys.stderr)
    sys.exit(1)
EOF
}

wait_healthy() { # $1 = url, ~30 s
  local i
  for i in $(seq 1 60); do
    curl -fsS -m 1 "$1" >/dev/null 2>&1 && return 0
    sleep 0.5
  done
  return 1
}

cmd_up() {
  preflight || exit 1
  mkdir -p "$RUN_DIR"
  local failed=0 name dir args url
  while IFS='|' read -r name dir args url; do
    if is_running "$name"; then echo "  $name: already running (pid $(cat "$RUN_DIR/$name.pid"))"; continue; fi
    # a process we did not start may already hold the port: say so instead of starting a second one that cannot bind
    if [ "$url" != "-" ] && curl -fsS -m 1 "$url" >/dev/null 2>&1; then
      echo "  $name: something else already answers on $url, leaving it alone"; continue
    fi
    # shellcheck disable=SC2086
    ( cd "$ROOT/$dir" && exec "$PY" $args ) >"$RUN_DIR/$name.log" 2>&1 &
    echo $! >"$RUN_DIR/$name.pid"
    if [ "$url" != "-" ]; then
      if wait_healthy "$url"; then echo "  $name: up (pid $(cat "$RUN_DIR/$name.pid")) $url"
      else echo "  $name: did NOT become healthy, see $RUN_DIR/$name.log" >&2; failed=1; fi
    else
      sleep 2   # a worker has no port: if it is still alive after a moment it got past configuration and imports
      if is_running "$name"; then echo "  $name: up (pid $(cat "$RUN_DIR/$name.pid"))"
      else echo "  $name: exited at start, see $RUN_DIR/$name.log" >&2; failed=1; fi
    fi
  done < <(each)
  [ "$failed" -eq 0 ] || { echo "Some processes failed. 'scripts/run_services.sh down' cleans up." >&2; exit 1; }
}

cmd_status() {
  local name dir args url code=0
  while IFS='|' read -r name dir args url; do
    if is_running "$name"; then echo "  $name: running (pid $(cat "$RUN_DIR/$name.pid"))"
    else echo "  $name: stopped"; code=1; fi
  done < <(each)
  return "$code"
}

cmd_down() {
  local name dir args url pid i
  [ -d "$RUN_DIR" ] || { echo "Nothing to stop."; return 0; }
  while IFS='|' read -r name dir args url; do
    if is_running "$name"; then
      pid="$(cat "$RUN_DIR/$name.pid")"
      kill -TERM "$pid" 2>/dev/null
      for i in $(seq 1 40); do kill -0 "$pid" 2>/dev/null || break; sleep 0.25; done   # up to 10 s to finish the message in hand
      if kill -0 "$pid" 2>/dev/null; then kill -KILL "$pid" 2>/dev/null; echo "  $name: did not stop in 10 s, killed"
      else echo "  $name: stopped"; fi
    fi
    rm -f "$RUN_DIR/$name.pid"
  done < <(each)
}

cmd_logs() {
  [ -d "$RUN_DIR" ] || { echo "No logs yet: run 'up' first." >&2; exit 1; }
  if [ $# -gt 0 ]; then tail -n 100 -f "$RUN_DIR/$1.log"; else tail -n 20 -f "$RUN_DIR"/*.log; fi
}

case "${1:-}" in
  up) cmd_up ;;
  down) cmd_down ;;
  status) cmd_status ;;
  logs) shift; cmd_logs "$@" ;;
  *) echo "usage: $0 up|down|status|logs [service]" >&2; exit 2 ;;
esac
