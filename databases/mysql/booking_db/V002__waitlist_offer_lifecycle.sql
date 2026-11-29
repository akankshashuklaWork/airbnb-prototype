-- booking_db waitlist offer lifecycle (applied after V001; docker-entrypoint runs files without a default schema)
USE booking_db;

CREATE TABLE IF NOT EXISTS schema_migrations (
  version      VARCHAR(100) NOT NULL,
  applied_at   DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (version)
) ENGINE=InnoDB;

ALTER TABLE waitlist_entries
  MODIFY COLUMN status ENUM(
    'WAITING',
    'OFFERING',
    'OFFERED',
    'ACCEPTED',
    'RELEASING',
    'EXPIRED',
    'LEFT'
  ) NOT NULL DEFAULT 'WAITING',
  ADD COLUMN guest_count SMALLINT NOT NULL DEFAULT 1 AFTER guest_id,
  ADD COLUMN trace_id VARCHAR(48) NULL AFTER offer_expires_at,
  ADD COLUMN offer_reservation_id VARCHAR(48) NULL,
  ADD COLUMN offer_triggered_by_reservation_id VARCHAR(48) NULL,
  ADD COLUMN offer_trace_id VARCHAR(48) NULL,
  ADD COLUMN offer_release_target ENUM('LEFT', 'EXPIRED') NULL,
  ADD COLUMN offer_release_reason ENUM('OFFER_TIMEOUT', 'DATES_TAKEN') NULL,
  ADD COLUMN accept_idempotency_key VARCHAR(100) NULL,
  ADD COLUMN accepted_at DATETIME(3) NULL,
  ADD UNIQUE KEY uq_waitlist_offer_reservation (offer_reservation_id),
  ADD UNIQUE KEY uq_waitlist_accept_idempotency (guest_id, accept_idempotency_key),
  ADD KEY idx_waitlist_offer_expiry (status, offer_expires_at);

INSERT INTO schema_migrations (version)
VALUES ('V002__waitlist_offer_lifecycle.sql')
ON DUPLICATE KEY UPDATE version = VALUES(version);
