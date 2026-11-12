-- booking_db (owner: booking-service API + workers) — see docs/database-design.md §4
CREATE DATABASE IF NOT EXISTS booking_db CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE booking_db;

CREATE TABLE reservations (
  reservation_id      VARCHAR(48)   NOT NULL,
  property_id         VARCHAR(48)   NOT NULL,
  guest_id            VARCHAR(48)   NOT NULL,
  host_id             VARCHAR(48)   NOT NULL,
  check_in            DATE          NOT NULL,
  check_out           DATE          NOT NULL,
  guest_count         TINYINT UNSIGNED NOT NULL,
  price_breakdown     JSON          NOT NULL,
  booking_datetime    DATETIME(3)   NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  status              ENUM('PENDING','CONFIRMED','DECLINED','REJECTED','CANCELLED','EXPIRED') NOT NULL,
  cancelled_by        ENUM('guest','host') NULL,
  cancellation_reason VARCHAR(500)  NULL,
  guest_message       VARCHAR(1000) NULL,
  idempotency_key     VARCHAR(200)  NOT NULL,
  ai_task_id          VARCHAR(48)   NULL,
  trace_id            VARCHAR(80)   NOT NULL,
  row_version         INT UNSIGNED  NOT NULL DEFAULT 1,
  updated_datetime    DATETIME(3)   NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (reservation_id),
  UNIQUE KEY uq_res_idem (idempotency_key),
  KEY idx_res_property (property_id, status, check_in),
  KEY idx_res_guest    (guest_id, booking_datetime),
  KEY idx_res_host     (host_id, status, booking_datetime),
  KEY idx_res_status   (status, booking_datetime),
  KEY idx_res_trace    (trace_id),
  CONSTRAINT chk_res_dates  CHECK (check_out > check_in),
  CONSTRAINT chk_res_guests CHECK (guest_count > 0),
  CONSTRAINT chk_res_cancel CHECK (status <> 'CANCELLED' OR cancelled_by IS NOT NULL),
  CONSTRAINT chk_res_host_cancel_reason CHECK (cancelled_by IS NULL OR cancelled_by = 'guest' OR cancellation_reason IS NOT NULL)
) ENGINE=InnoDB;

CREATE TABLE reservation_status_history (
  history_id     BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  reservation_id VARCHAR(48) NOT NULL,
  from_status    VARCHAR(16) NULL,
  to_status      VARCHAR(16) NOT NULL,
  changed_by     VARCHAR(64) NOT NULL,
  reason         VARCHAR(500) NULL,
  trace_id       VARCHAR(80) NOT NULL,
  changed_at     DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (history_id),
  KEY idx_hist_res (reservation_id, changed_at),
  CONSTRAINT fk_hist_res FOREIGN KEY (reservation_id) REFERENCES reservations(reservation_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE ai_approvals (
  task_id                 VARCHAR(48) NOT NULL,
  approval_id             VARCHAR(48) NOT NULL,
  decision                ENUM('APPROVED_AS_IS','EDITED','REJECTED') NOT NULL,
  recommended_property_id VARCHAR(48) NOT NULL,
  decided_by              VARCHAR(64) NOT NULL,
  decided_at              DATETIME(3) NOT NULL,
  PRIMARY KEY (task_id)
) ENGINE=InnoDB;

CREATE TABLE waitlist_entries (
  waitlist_id      VARCHAR(48) NOT NULL,
  property_id      VARCHAR(48) NOT NULL,
  guest_id         VARCHAR(48) NOT NULL,
  check_in         DATE NOT NULL,
  check_out        DATE NOT NULL,
  status           ENUM('WAITING','OFFERED','ACCEPTED','EXPIRED','LEFT') NOT NULL DEFAULT 'WAITING',
  joined_at        DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  offer_expires_at DATETIME(3) NULL,
  PRIMARY KEY (waitlist_id),
  UNIQUE KEY uq_wait_entry (property_id, guest_id, check_in, check_out),
  KEY idx_wait_queue (property_id, check_in, check_out, status, joined_at),
  CONSTRAINT chk_wait_dates CHECK (check_out > check_in)
) ENGINE=InnoDB;

CREATE TABLE outbox_events (
  id           BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  topic        VARCHAR(100) NOT NULL,
  msg_key      VARCHAR(100) NOT NULL,
  envelope     JSON         NOT NULL,
  created_at   DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  published_at DATETIME(3)  NULL,
  PRIMARY KEY (id),
  KEY idx_outbox_unpublished (published_at, id)
) ENGINE=InnoDB;

CREATE TABLE processed_events (
  consumer_group  VARCHAR(64)  NOT NULL,
  idempotency_key VARCHAR(200) NOT NULL,
  trace_id        VARCHAR(80)  NOT NULL,
  outcome         VARCHAR(32)  NOT NULL DEFAULT 'DONE',
  processed_at    DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (consumer_group, idempotency_key)
) ENGINE=InnoDB;

CREATE TABLE api_idempotency (
  idem_key      VARCHAR(100) NOT NULL,
  endpoint      VARCHAR(80)  NOT NULL,
  actor_id      VARCHAR(64)  NOT NULL,
  request_hash  CHAR(64)     NOT NULL,
  status_code   SMALLINT     NOT NULL,
  response_body JSON         NOT NULL,
  created_at    DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (idem_key, endpoint, actor_id)
) ENGINE=InnoDB;
