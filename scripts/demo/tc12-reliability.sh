#!/usr/bin/env bash
# TC-12 on AWS EKS: one booking through the async workflow, then a DUPLICATE and a MALFORMED event.
#   bash scripts/demo/tc12-reliability.sh trace-xxxxxxxx      (the trace id of a booking made in the UI)
# Writes to the live Kafka: one copy of an existing event (skipped by design) and one broken message (goes to the DLQ).
set -u
T="${1:?usage: bash tc12-reliability.sh <trace-id>}"
export AWS_PROFILE=airbnb-prototype
k() { kubectl --context airbnb-prototype -n airbnb "$@"; }
kb() { k exec "$@"; }
bs="--bootstrap-server localhost:9092"
sql() { k exec mysql-0 -- sh -c "mysql -uroot -p\"\$MYSQL_ROOT_PASSWORD\" -t -e \"$1\"" 2>&1 | grep -v Warning; }
steps() { k exec mongo-0 -- mongosh rental_mongo --quiet --eval "$1.forEach(s=>print(s.timestamp.toISOString().slice(11,23), String(s.event_type).padEnd(22), String(s.service).padEnd(18), String(s.status).padEnd(18), (s.attempts!=null?'attempts='+s.attempts:''), (s.error||'')))"; }
step() { printf '\n\033[1;36m===== %s =====\033[0m\n' "$1"; read -r -p "(Enter) " _; }
count() { sql "SELECT COUNT(*) AS reservations_for_this_trace FROM booking_db.reservations WHERE trace_id='$T';"; }

step "1. ASYNC: the API answered 202; the worker did the write. Step log for $T"
steps "db.step_log.find({trace_id:'$T'}).sort({timestamp:1})"
count

step "2. DUPLICATE: re-send the exact same booking.requested message (same key, same idempotency_key)"
MSG=$(kb kafka-0 -- /opt/kafka/bin/kafka-console-consumer.sh $bs --topic booking.requested --from-beginning --timeout-ms 8000 \
      --property print.key=true --property key.separator='|' 2>/dev/null | grep "$T" | head -1)
[ -n "$MSG" ] || { echo "No booking.requested event with $T"; exit 1; }
echo "$MSG" | cut -c1-200
echo "$MSG" | kb -i kafka-0 -- /opt/kafka/bin/kafka-console-producer.sh $bs --topic booking.requested \
  --property parse.key=true --property key.separator='|'
echo "sent. waiting 6 s for the worker..."; sleep 6

step "2b. DUPLICATE result: the worker skipped it, still ONE reservation"
steps "db.step_log.find({trace_id:'$T', event_type:'booking.requested'}).sort({timestamp:1})"
count

step "3. MALFORMED: send a broken message to booking.requested"
echo -n "DLQ before: "; kb kafka-0 -- /opt/kafka/bin/kafka-get-offsets.sh $bs --topic booking.requested.dlq
echo '{"event_type":"booking.requested","trace_id":"not-a-valid-trace"' | \
  kb -i kafka-0 -- /opt/kafka/bin/kafka-console-producer.sh $bs --topic booking.requested
echo "sent. waiting 6 s..."; sleep 6
echo -n "DLQ after:  "; kb kafka-0 -- /opt/kafka/bin/kafka-get-offsets.sh $bs --topic booking.requested.dlq

step "3b. MALFORMED result: rejected and dead-lettered, never written to MySQL"
steps "db.step_log.find({status:{\$in:['REJECTED_ENVELOPE','DLQ_PERMANENT']}, event_type:/booking.requested/}).sort({timestamp:-1}).limit(3)"
echo "--- newest message in booking.requested.dlq:"
kb kafka-0 -- /opt/kafka/bin/kafka-console-consumer.sh $bs --topic booking.requested.dlq --from-beginning --timeout-ms 8000 2>/dev/null | tail -1 | cut -c1-400

step "4. OFFSETS: the worker moved past both messages (LAG 0), nothing is stuck"
kb kafka-0 -- /opt/kafka/bin/kafka-consumer-groups.sh $bs --describe --group booking-worker 2>/dev/null \
  | awk '{printf "%-16s %-20s %-4s %-8s %-8s %-4s\n",$1,$2,$3,$4,$5,$6}'

step "5. RETRY: retries recorded on this cluster (ATTEMPT_FAILED = retried, DLQ_TRANSIENT_EXHAUSTED = gave up after 3)"
k exec mongo-0 -- mongosh rental_mongo --quiet --eval \
  "db.step_log.aggregate([{\$match:{status:{\$in:['ATTEMPT_FAILED','DLQ_TRANSIENT_EXHAUSTED','DUPLICATE_SKIPPED','DLQ_PERMANENT','REJECTED_ENVELOPE']}}},{\$group:{_id:'\$status',n:{\$sum:1}}}]).forEach(r=>print(String(r._id).padEnd(26), r.n))"

printf '\n\033[1;32mDone: duplicate skipped, malformed dead-lettered, one reservation, LAG 0.\033[0m\n'
