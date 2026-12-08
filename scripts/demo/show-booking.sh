#!/usr/bin/env bash
# Follow ONE booking through Kafka, logs and MySQL on the AWS EKS deployment.
#   bash scripts/demo/show-booking.sh trace-xxxxxxxx
# Press Enter between sections so you can talk.
set -u
T="${1:?usage: bash show-booking.sh <trace-id>}"
export AWS_PROFILE=airbnb-prototype
k() { kubectl --context airbnb-prototype -n airbnb "$@"; }
kafka() { k exec kafka-0 -- /opt/kafka/bin/"$@" --bootstrap-server localhost:9092; }
sql() { k exec mysql-0 -- sh -c "mysql -uroot -p\"\$MYSQL_ROOT_PASSWORD\" -t -e \"$1\"" 2>&1 | grep -v Warning; }
step() { printf '\n\033[1;36m===== %s =====\033[0m\n' "$1"; read -r -p "(Enter) " _; }

step "1. KAFKA: the booking.requested event for $T (the envelope)"
kafka kafka-console-consumer.sh --topic booking.requested --from-beginning --timeout-ms 8000 2>/dev/null | grep "$T"

step "1b. KAFKA: the booking.approved event (same trace id)"
kafka kafka-console-consumer.sh --topic booking.approved --from-beginning --timeout-ms 8000 2>/dev/null | grep "$T"

step "1c. KAFKA: consumer groups (LAG 0 = everything handled)"
kafka kafka-consumer-groups.sh --describe --group booking-worker --group analytics-logger 2>/dev/null \
  | grep -E "^GROUP|booking\.(requested|pending|approved)" | awk '!(/^GROUP/ && seen++)' | awk '{printf "%-17s %-18s %-4s %-8s %-8s %-4s\n",$1,$2,$3,$4,$5,$6}'

step "2. LOGS: every event of this booking, from the MongoDB event log"
k exec mongo-0 -- mongosh rental_mongo --quiet --eval \
  "db.event_log.find({trace_id:'$T'},{_id:0,event_type:1,timestamp:1}).sort({timestamp:1}).forEach(e=>print(e.timestamp, e.event_type))"

step "2b. LOGS: which service handled each event, status, attempts, latency (MongoDB step log)"
k exec mongo-0 -- mongosh rental_mongo --quiet --eval \
  "db.step_log.find({trace_id:'$T'}).sort({timestamp:1}).forEach(s=>print(s.timestamp.toISOString().slice(11,23), (s.event_type||'').padEnd(18), (s.service||'').padEnd(26), (s.status||'').padEnd(10), 'attempts='+s.attempts, s.latency_ms+' ms'))"

step "3. DATABASE: the reservation (compare with the Trips page)"
sql "SELECT reservation_id, status, check_in, check_out, guest_count FROM booking_db.reservations WHERE trace_id='$T'\G"

step "3b. DATABASE: status history"
sql "SELECT h.from_status, h.to_status, h.changed_by, h.changed_at FROM booking_db.reservation_status_history h
     JOIN booking_db.reservations r ON r.reservation_id=h.reservation_id WHERE r.trace_id='$T' ORDER BY h.changed_at;"

step "3c. DATABASE: nights now held for this booking (nobody else can book them)"
sql "SELECT n.property_id, n.night FROM property_db.calendar_nights n
     JOIN property_db.availability_blocks b ON b.availability_id=n.availability_id
     JOIN booking_db.reservations r ON r.reservation_id=b.reservation_id WHERE r.trace_id='$T' ORDER BY n.night;"

printf '\n\033[1;32mDone: same trace id in Kafka, logs and MySQL.\033[0m\n'
