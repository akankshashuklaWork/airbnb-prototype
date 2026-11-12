-- user_db (owner: user-service) — see docs/database-design.md §2
CREATE DATABASE IF NOT EXISTS user_db CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE user_db;

CREATE TABLE guests (
  guest_id                 VARCHAR(48)  NOT NULL,
  first_name               VARCHAR(80)  NOT NULL,
  last_name                VARCHAR(80)  NOT NULL,
  email                    VARCHAR(255) NOT NULL,
  phone                    VARCHAR(32)  NULL,
  location                 VARCHAR(120) NULL,
  profile_photo_url        VARCHAR(500) NULL,
  preferences              JSON         NULL,
  saved_properties_count   INT UNSIGNED NOT NULL DEFAULT 0,
  booking_count            INT UNSIGNED NOT NULL DEFAULT 0,
  profile_created_datetime DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  deleted_at               DATETIME(3)  NULL,
  PRIMARY KEY (guest_id),
  UNIQUE KEY uq_guests_email (email),
  KEY idx_guests_name (last_name, first_name),
  KEY idx_guests_location (location),
  CONSTRAINT chk_guests_email CHECK (email LIKE '%_@_%')
) ENGINE=InnoDB;

CREATE TABLE hosts (
  host_id              VARCHAR(48)  NOT NULL,
  name                 VARCHAR(160) NOT NULL,
  email                VARCHAR(255) NOT NULL,
  phone                VARCHAR(32)  NULL,
  profile_photo_url    VARCHAR(500) NULL,
  verification_status  ENUM('UNVERIFIED','PENDING','VERIFIED') NOT NULL DEFAULT 'UNVERIFIED',
  response_rate        DECIMAL(5,2) NOT NULL DEFAULT 0,
  response_time        INT UNSIGNED NOT NULL DEFAULT 0,
  host_since           DATE         NOT NULL,
  access_level         ENUM('BASIC','VERIFIED','ADMIN') NOT NULL DEFAULT 'BASIC',
  deleted_at           DATETIME(3)  NULL,
  PRIMARY KEY (host_id),
  UNIQUE KEY uq_hosts_email (email),
  CONSTRAINT chk_hosts_rate CHECK (response_rate BETWEEN 0 AND 100)
) ENGINE=InnoDB;

CREATE TABLE credentials (
  role          ENUM('guest','host') NOT NULL,
  user_id       VARCHAR(48)  NOT NULL,
  email         VARCHAR(255) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  PRIMARY KEY (role, user_id),
  UNIQUE KEY uq_credentials_email_role (role, email)
) ENGINE=InnoDB;

CREATE TABLE processed_events (
  consumer_group  VARCHAR(64)  NOT NULL,
  idempotency_key VARCHAR(200) NOT NULL,
  trace_id        VARCHAR(80)  NOT NULL,
  outcome         VARCHAR(32)  NOT NULL DEFAULT 'DONE',
  processed_at    DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (consumer_group, idempotency_key)
) ENGINE=InnoDB;
