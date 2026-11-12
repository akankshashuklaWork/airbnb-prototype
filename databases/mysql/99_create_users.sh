#!/bin/sh
# Runs once, on first MySQL start (docker-entrypoint-initdb.d). One DB user per service schema (database-per-service, ADR-007).
# Services get DML only; schema changes are applied by the migration/init scripts as root.
set -eu

mysql -uroot -p"${MYSQL_ROOT_PASSWORD}" <<SQL
CREATE USER IF NOT EXISTS 'user_svc'@'%'     IDENTIFIED BY '${USER_DB_PASSWORD}';
CREATE USER IF NOT EXISTS 'property_svc'@'%' IDENTIFIED BY '${PROPERTY_DB_PASSWORD}';
CREATE USER IF NOT EXISTS 'booking_svc'@'%'  IDENTIFIED BY '${BOOKING_DB_PASSWORD}';

GRANT SELECT, INSERT, UPDATE, DELETE ON user_db.*     TO 'user_svc'@'%';
GRANT SELECT, INSERT, UPDATE, DELETE ON property_db.* TO 'property_svc'@'%';
GRANT SELECT, INSERT, UPDATE, DELETE ON booking_db.*  TO 'booking_svc'@'%';
FLUSH PRIVILEGES;
SQL
