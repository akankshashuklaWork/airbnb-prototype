#!/bin/sh
# The five reliability tests (REQ-REL-03, R-10.7), each from one command, each writing its own evidence file:
#   service outage · consumer restart · duplicate event · malformed event · unavailable-date conflict
# Needs the stack up (make up && make topics). Usage (repo root):  sh scripts/test_reliability.sh   or   make test-reliability
PY=${PY:-.venv/bin/python}
OUT=docs/evidence/S9
TS=$(date -u +%Y%m%dT%H%M%SZ)
T=services/booking-service/tests
mkdir -p "$OUT"
status=0

run() {  # run <name> <pytest node id>...
  name=$1; shift
  file="$OUT/reliability-$name-$TS.txt"
  {
    echo "# REQ-REL-03 reliability test: $name, $TS"
    echo "# command: $PY -m pytest $* -v -s"
    "$PY" -m pytest "$@" -v -s -p no:cacheprovider
  } > "$file" 2>&1 || status=1
  printf '%-26s %s\n' "$name" "$(grep -E '[0-9]+ (passed|failed)' "$file" | tail -1)"
}

run service-outage "$T/test_e2e.py::test_property_service_outage_retries_then_dead_letters_and_a_replay_succeeds"
run consumer-restart "$T/test_recovery.py::test_killing_the_worker_mid_stream_and_restarting_loses_and_duplicates_nothing" \
  "$T/test_recovery.py::test_a_crash_before_or_after_the_database_write_is_recovered_exactly_once"
run duplicate-event "$T/test_e2e.py::test_the_same_kafka_message_delivered_twice_makes_one_reservation"
run malformed-event "$T/test_recovery.py::test_malformed_events_go_to_the_dead_letter_topic_and_never_block_the_good_ones"
run unavailable-date-conflict \
  "$T/test_approve_e2e.py::test_when_the_host_blocked_a_night_meanwhile_the_request_is_declined_by_the_real_ledger" \
  "$T/test_instant_book_e2e.py::test_a_host_block_makes_the_instant_request_rejected_and_a_cancel_makes_the_dates_bookable_again"
exit $status
