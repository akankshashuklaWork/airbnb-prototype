-- property_db (owner: property-service) — see docs/database-design.md §3 and §5 (double-booking guard)
CREATE DATABASE IF NOT EXISTS property_db CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE property_db;

CREATE TABLE amenities (
  amenity VARCHAR(40) NOT NULL,
  PRIMARY KEY (amenity)
) ENGINE=InnoDB;

CREATE TABLE properties (
  property_id          VARCHAR(48)   NOT NULL,
  host_id              VARCHAR(48)   NOT NULL,
  title                VARCHAR(160)  NOT NULL,
  description          TEXT          NOT NULL,
  property_type        ENUM('APARTMENT','HOUSE','CONDO','ROOM','CABIN','LOFT','VILLA') NOT NULL,
  address_line         VARCHAR(200)  NOT NULL,
  city                 VARCHAR(80)   NOT NULL,
  state                VARCHAR(40)   NOT NULL,
  country              CHAR(2)       NOT NULL DEFAULT 'US',
  postal_code          VARCHAR(16)   NULL,
  latitude             DECIMAL(9,6)  NULL,
  longitude            DECIMAL(9,6)  NULL,
  capacity             TINYINT UNSIGNED NOT NULL,
  bedrooms             TINYINT UNSIGNED NOT NULL,
  bathrooms            DECIMAL(3,1)  NOT NULL,
  nightly_price        DECIMAL(10,2) NOT NULL,
  cleaning_fee         DECIMAL(10,2) NOT NULL DEFAULT 0,
  instant_book         BOOLEAN       NOT NULL DEFAULT FALSE,
  status               ENUM('DRAFT','ACTIVE','INACTIVE','DELETED') NOT NULL DEFAULT 'ACTIVE',
  rating               DECIMAL(3,2)  NOT NULL DEFAULT 0,
  review_count         INT UNSIGNED  NOT NULL DEFAULT 0,
  row_version          INT UNSIGNED  NOT NULL DEFAULT 1,
  availability_version INT UNSIGNED  NOT NULL DEFAULT 0,
  created_datetime     DATETIME(3)   NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_datetime     DATETIME(3)   NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (property_id),
  KEY idx_prop_search   (status, city, property_type, nightly_price),
  KEY idx_prop_rating   (status, city, rating),
  KEY idx_prop_host     (host_id, status),
  FULLTEXT KEY ft_prop_text (title, description),
  CONSTRAINT chk_prop_price    CHECK (nightly_price > 0),
  CONSTRAINT chk_prop_cleaning CHECK (cleaning_fee >= 0),
  CONSTRAINT chk_prop_capacity CHECK (capacity > 0 AND bedrooms >= 0 AND bathrooms >= 0),
  CONSTRAINT chk_prop_rating   CHECK (rating BETWEEN 0 AND 5)
) ENGINE=InnoDB;

CREATE TABLE property_amenities (
  property_id VARCHAR(48) NOT NULL,
  amenity     VARCHAR(40) NOT NULL,
  PRIMARY KEY (property_id, amenity),
  KEY idx_amenity_prop (amenity, property_id),
  CONSTRAINT fk_pa_prop FOREIGN KEY (property_id) REFERENCES properties(property_id) ON DELETE CASCADE,
  CONSTRAINT fk_pa_amen FOREIGN KEY (amenity)     REFERENCES amenities(amenity)
) ENGINE=InnoDB;

CREATE TABLE property_images (
  image_id    VARCHAR(48)  NOT NULL,
  property_id VARCHAR(48)  NOT NULL,
  url         VARCHAR(500) NOT NULL,
  alt_text    VARCHAR(200) NOT NULL,
  position    TINYINT UNSIGNED NOT NULL DEFAULT 0,
  PRIMARY KEY (image_id),
  UNIQUE KEY uq_img_pos (property_id, position),
  CONSTRAINT fk_img_prop FOREIGN KEY (property_id) REFERENCES properties(property_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE saved_properties (
  guest_id    VARCHAR(48) NOT NULL,
  property_id VARCHAR(48) NOT NULL,
  saved_at    DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (guest_id, property_id),
  KEY idx_saved_prop (property_id),
  CONSTRAINT fk_saved_prop FOREIGN KEY (property_id) REFERENCES properties(property_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE availability_blocks (
  availability_id  VARCHAR(48) NOT NULL,
  property_id      VARCHAR(48) NOT NULL,
  start_date       DATE        NOT NULL,
  end_date         DATE        NOT NULL,
  status           ENUM('ACTIVE','RELEASED') NOT NULL DEFAULT 'ACTIVE',
  source           ENUM('HOST','RESERVATION') NOT NULL,
  reservation_id   VARCHAR(48) NULL,
  updated_datetime DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (availability_id),
  UNIQUE KEY uq_block_reservation (reservation_id),
  KEY idx_block_prop (property_id, status, start_date, end_date),
  CONSTRAINT fk_block_prop FOREIGN KEY (property_id) REFERENCES properties(property_id) ON DELETE CASCADE,
  CONSTRAINT chk_block_dates CHECK (end_date > start_date),
  CONSTRAINT chk_block_len   CHECK (DATEDIFF(end_date, start_date) <= 365)
) ENGINE=InnoDB;

-- THE DOUBLE-BOOKING GUARD (ADR-003): one row per occupied night; the primary key makes a second claim impossible.
CREATE TABLE calendar_nights (
  property_id     VARCHAR(48) NOT NULL,
  night           DATE        NOT NULL,
  availability_id VARCHAR(48) NOT NULL,
  PRIMARY KEY (property_id, night),
  KEY idx_nights_block (availability_id),
  CONSTRAINT fk_night_block FOREIGN KEY (availability_id) REFERENCES availability_blocks(availability_id) ON DELETE CASCADE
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

INSERT INTO amenities(amenity) VALUES
 ('wifi'),('kitchen'),('parking'),('pool'),('air_conditioning'),('heating'),('washer'),('dryer'),
 ('workspace'),('gym'),('ev_charger'),('tv'),('hot_tub'),('bbq'),('balcony'),('fireplace');
-- 'pet_friendly' is intentionally NOT seeded: it is our rehearsal for the live change request (R-13.12).
