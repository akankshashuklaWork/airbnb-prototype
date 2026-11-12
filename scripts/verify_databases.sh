#!/bin/sh
# Evidence for REQ-DB-01 / REQ-DB-02: do the creation scripts build what the design says, and do the constraints really
# reject bad data? Every "EXPECT ERROR" line below must be followed by a MySQL/Mongo error in the output.
# Leaves the databases unchanged (MySQL: rolled back; Mongo: cleaned up).   Run:  sh scripts/verify_databases.sh
set -u
ROOT_PW="${MYSQL_ROOT_PASSWORD:-dev_root_pw}"
mysql_root() { docker exec -i rental-mysql mysql -uroot -p"$ROOT_PW" --force --unbuffered "$@" 2>&1 | grep -v "Using a password"; }

echo "=== verify_databases.sh  $(date -u +%Y-%m-%dT%H:%M:%SZ) ==="
echo
echo "--- MySQL: tables per schema (design: user_db 4, property_db 10, booking_db 7)"
mysql_root -N -B -e "SELECT table_schema, COUNT(*) FROM information_schema.tables WHERE table_schema IN ('user_db','property_db','booking_db') AND table_type='BASE TABLE' GROUP BY table_schema ORDER BY 1"
echo "--- MySQL: seeded amenity vocabulary (16 expected, no pet_friendly)"
mysql_root -N -B -e "SELECT COUNT(*), SUM(amenity='pet_friendly') FROM property_db.amenities"
echo "--- MySQL: per-service users"
mysql_root -N -B -e "SELECT user FROM mysql.user WHERE user LIKE '%_svc' ORDER BY 1"

echo
echo "--- MySQL: constraint tests (inside a transaction that is rolled back at the end)"
mysql_root <<'SQL'
START TRANSACTION;
SELECT 'setup: insert a property and a host block covering nights 2026-12-02 and 2026-12-03' AS step;
INSERT INTO property_db.properties(property_id,host_id,title,description,property_type,address_line,city,state,capacity,bedrooms,bathrooms,nightly_price)
  VALUES ('property-t1','host-t1','t','d','APARTMENT','1 Test St','San Jose','CA',2,1,1.0,100.00);
INSERT INTO property_db.availability_blocks(availability_id,property_id,start_date,end_date,source,reservation_id)
  VALUES ('availability-t1','property-t1','2026-12-02','2026-12-04','RESERVATION','reservation-t1');
INSERT INTO property_db.calendar_nights(property_id,night,availability_id) VALUES ('property-t1','2026-12-02','availability-t1'),('property-t1','2026-12-03','availability-t1');

SELECT 'EXPECT ERROR 1062 - DOUBLE BOOKING: a second reservation claims night 2026-12-03' AS test;
INSERT INTO property_db.availability_blocks(availability_id,property_id,start_date,end_date,source,reservation_id)
  VALUES ('availability-t2','property-t1','2026-12-03','2026-12-05','RESERVATION','reservation-t2');
INSERT INTO property_db.calendar_nights(property_id,night,availability_id) VALUES ('property-t1','2026-12-03','availability-t2'),('property-t1','2026-12-04','availability-t2');

SELECT 'EXPECT ERROR 1062 - the same reservation_id cannot own two blocks (idempotent RESERVE)' AS test;
INSERT INTO property_db.availability_blocks(availability_id,property_id,start_date,end_date,source,reservation_id)
  VALUES ('availability-t3','property-t1','2026-12-10','2026-12-12','RESERVATION','reservation-t1');

SELECT 'EXPECT ERROR 3819 - block end must be after start' AS test;
INSERT INTO property_db.availability_blocks(availability_id,property_id,start_date,end_date,source) VALUES ('availability-t4','property-t1','2026-12-05','2026-12-05','HOST');

SELECT 'EXPECT ERROR 3819 - nightly_price must be > 0' AS test;
INSERT INTO property_db.properties(property_id,host_id,title,description,property_type,address_line,city,state,capacity,bedrooms,bathrooms,nightly_price)
  VALUES ('property-t2','host-t1','t','d','APARTMENT','1 Test St','San Jose','CA',2,1,1.0,0);

SELECT 'EXPECT ERROR 1452 - image for a property that does not exist' AS test;
INSERT INTO property_db.property_images(image_id,property_id,url,alt_text,position) VALUES ('image-t1','property-nope','u','a',0);

SELECT 'EXPECT ERROR 1452 - unknown amenity (vocabulary is controlled)' AS test;
INSERT INTO property_db.property_amenities(property_id,amenity) VALUES ('property-t1','pet_friendly');

SELECT 'EXPECT ERROR 1062 - duplicate guest email' AS test;
INSERT INTO user_db.guests(guest_id,first_name,last_name,email) VALUES ('guest-t1','A','B','a@example.test');
INSERT INTO user_db.guests(guest_id,first_name,last_name,email) VALUES ('guest-t2','C','D','a@example.test');

SELECT 'EXPECT ERROR 3819 - reservation check_out must be after check_in' AS test;
INSERT INTO booking_db.reservations(reservation_id,property_id,guest_id,host_id,check_in,check_out,guest_count,price_breakdown,status,idempotency_key,trace_id)
  VALUES ('reservation-t3','property-t1','guest-t1','host-t1','2026-12-05','2026-12-05',2,'{}','PENDING','idem-0001','trace-test-0001');

SELECT 'EXPECT ERROR 3819 - a host cancellation requires a reason' AS test;
INSERT INTO booking_db.reservations(reservation_id,property_id,guest_id,host_id,check_in,check_out,guest_count,price_breakdown,status,cancelled_by,idempotency_key,trace_id)
  VALUES ('reservation-t4','property-t1','guest-t1','host-t1','2026-12-05','2026-12-07',2,'{}','CANCELLED','host','idem-0002','trace-test-0002');

SELECT 'EXPECT SUCCESS - a valid reservation, then EXPECT ERROR 1062 for the same idempotency_key (duplicate request)' AS test;
INSERT INTO booking_db.reservations(reservation_id,property_id,guest_id,host_id,check_in,check_out,guest_count,price_breakdown,status,idempotency_key,trace_id)
  VALUES ('reservation-t5','property-t1','guest-t1','host-t1','2026-12-05','2026-12-07',2,'{}','PENDING','idem-0003','trace-test-0003');
INSERT INTO booking_db.reservations(reservation_id,property_id,guest_id,host_id,check_in,check_out,guest_count,price_breakdown,status,idempotency_key,trace_id)
  VALUES ('reservation-t6','property-t1','guest-t1','host-t1','2026-12-05','2026-12-07',2,'{}','PENDING','idem-0003','trace-test-0004');

SELECT 'EXPECT ERROR 1062 - processed_events: the same (consumer_group, idempotency_key) twice' AS test;
INSERT INTO booking_db.processed_events(consumer_group,idempotency_key,trace_id) VALUES ('booking-worker','k-1','trace-test-0005');
INSERT INTO booking_db.processed_events(consumer_group,idempotency_key,trace_id) VALUES ('booking-worker','k-1','trace-test-0005');
ROLLBACK;
SELECT 'rolled back: rows left behind in property_db.properties =' AS cleanup, COUNT(*) FROM property_db.properties;
SQL

echo
echo "--- MySQL: service-user isolation (each service may only touch its own schema)"
echo "EXPECT SUCCESS: user_svc reads user_db"
docker exec -i rental-mysql mysql -uuser_svc -p"${USER_DB_PASSWORD:-dev_user_pw}" -N -B -e "SELECT COUNT(*) FROM user_db.guests" 2>&1 | grep -v "Using a password"
echo "EXPECT ERROR 1142: user_svc reads property_db"
docker exec -i rental-mysql mysql -uuser_svc -p"${USER_DB_PASSWORD:-dev_user_pw}" -N -B -e "SELECT COUNT(*) FROM property_db.properties" 2>&1 | grep -v "Using a password"
echo "EXPECT ERROR 1142: user_svc may not change the schema"
docker exec -i rental-mysql mysql -uuser_svc -p"${USER_DB_PASSWORD:-dev_user_pw}" -N -B -e "DROP TABLE user_db.guests" 2>&1 | grep -v "Using a password"

echo
echo "--- MongoDB: collections, validators, indexes"
docker exec -i rental-mongo mongosh --quiet --eval '
const r = db.getSiblingDB("rental_mongo");
print("collections: " + r.getCollectionNames().length);
print("with validators: " + r.getCollectionInfos().filter(c => c.options && c.options.validator).map(c => c.name).sort().join(", "));
print("event_log indexes: " + r.event_log.getIndexes().map(i => i.name).join(", "));
print("step_log TTL index (seconds): " + r.step_log.getIndexes().filter(i => i.expireAfterSeconds).map(i => i.expireAfterSeconds));
print("");
print("EXPECT ERROR (document validation): review with rating 9");
try { r.reviews.insertOne({review_id:"r-t1",reservation_id:"res-t1",property_id:"p",guest_id:"g",host_id:"h",rating:NumberInt(9),review_text:"x",created_datetime:new Date()}); print("UNEXPECTED: inserted"); }
catch (e) { print("rejected: error code " + e.code + " - " + String(e.message).slice(0, 70)); }
print("EXPECT SUCCESS: valid review");
r.reviews.insertOne({review_id:"r-t2",reservation_id:"res-t2",property_id:"p",guest_id:"g",host_id:"h",rating:NumberInt(4),review_text:"ok",created_datetime:new Date()});
print("inserted");
print("EXPECT ERROR (unique index): second review for the same reservation");
try { r.reviews.insertOne({review_id:"r-t3",reservation_id:"res-t2",property_id:"p",guest_id:"g",host_id:"h",rating:NumberInt(5),review_text:"dup",created_datetime:new Date()}); print("UNEXPECTED: inserted"); }
catch (e) { print("rejected: error code " + e.code + " - " + String(e.message).slice(0, 70)); }
print("EXPECT ERROR (unique index): duplicate event idempotency_key in event_log");
r.event_log.insertOne({idempotency_key:"k-t1", topic:"booking.requested", trace_id:"trace-t", timestamp:new Date()});
try { r.event_log.insertOne({idempotency_key:"k-t1", topic:"booking.requested", trace_id:"trace-t", timestamp:new Date()}); print("UNEXPECTED: inserted"); }
catch (e) { print("rejected: error code " + e.code + " - " + String(e.message).slice(0, 70)); }
r.reviews.deleteMany({review_id:{$in:["r-t1","r-t2","r-t3"]}}); r.event_log.deleteMany({idempotency_key:"k-t1"});
print("cleanup done: reviews=" + r.reviews.countDocuments() + " event_log=" + r.event_log.countDocuments());
'
echo
echo "--- MongoDB: init script is idempotent (run it a second time; must not error)"
docker exec rental-mongo mongosh --quiet --file /docker-entrypoint-initdb.d/001_init.js
echo "=== end ==="
