# Database Design — MySQL + MongoDB (Design Pack — Stage 6)

**Status:** DRAFT v1 for team review · **Traces to:** R-3.3–3.10, R-4.1–4.7, R-7.30, R-8.6, R-10.5–10.6, R-13.1, R-13.3
> **Unverified:** the SQL/JS below has not been executed yet. S0 must run it from scratch against real MySQL 8 and MongoDB 7 containers and save the output as evidence before anyone says "schema done".

---

## 1. Database assignment and justification (R-3.3)

| Data | Store | Why | Alternative rejected |
|---|---|---|---|
| Guests, hosts, credentials | **MySQL** (`user_db`) | Relational, unique email constraint, strong consistency | Mongo: no benefit; uniqueness/consistency weaker for identity |
| Properties, amenities, saved properties | **MySQL** (`property_db`) | Filtered/sorted queries need composite indexes; FK to host; price changes must be consistent | Mongo: workable for search, but joins with availability and `NOT EXISTS` date checks are natural in SQL |
| Availability blocks + per-night ledger | **MySQL** (`property_db`) | **The double-booking guard is a primary-key constraint** (5); only a transactional store with unique constraints gives this for free | Mongo transactions exist but constraint-based enforcement is the point of the lesson |
| Reservations, status history, waitlist, approvals-guard | **MySQL** (`booking_db`) | Status transitions must be atomic and reconstructable (R-10.6) | — |
| Outbox, processed_events, API idempotency | **MySQL** (each schema) | Must be written **in the same transaction** as the business write | — |
| Reviews, threads, messages | **MongoDB** | Flexible, append-heavy, nested documents (review categories, flags); no multi-row transactional invariant | MySQL: would force rigid schema for evolving fields |
| Event log, step log (traces) | **MongoDB** | Schema-flexible event payloads; high write volume; aggregation pipelines for dashboards | MySQL JSON columns: slower aggregation and awkward indexing |
| AI tasks, plans, property pools, debate messages, votes, approvals, feedback, agent versions, evaluation data | **MongoDB** | Nested documents ("rounds", "votes"), per-trace reconstruction | — |
| Cache (search results, presence counters) | **Redis** | Disposable, TTL | — |

One MySQL **server** with three **schemas** (`user_db`, `property_db`, `booking_db`), each with its own DB user that can only touch its own schema (database-per-service in the logical sense; one container to save laptop memory). One MongoDB database `rental_mongo`.

---

## 2. MySQL — `user_db` (owner: user-service)

```sql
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
  preferences              JSON         NULL,                      -- e.g. {"amenities":["kitchen"],"max_price":250}
  saved_properties_count   INT UNSIGNED NOT NULL DEFAULT 0,        -- denormalised; maintained by user-counter consumer
  booking_count            INT UNSIGNED NOT NULL DEFAULT 0,        -- denormalised; maintained by user-counter consumer
  profile_created_datetime DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  deleted_at               DATETIME(3)  NULL,                      -- soft delete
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
  response_rate        DECIMAL(5,2) NOT NULL DEFAULT 0,            -- percent 0-100
  response_time        INT UNSIGNED NOT NULL DEFAULT 0,            -- median minutes to first reply
  host_since           DATE         NOT NULL,
  access_level         ENUM('BASIC','VERIFIED','ADMIN') NOT NULL DEFAULT 'BASIC',
  deleted_at           DATETIME(3)  NULL,
  PRIMARY KEY (host_id),
  UNIQUE KEY uq_hosts_email (email),
  CONSTRAINT chk_hosts_rate CHECK (response_rate BETWEEN 0 AND 100)
) ENGINE=InnoDB;

-- Ours (not in professor's entity list): login support (assumption G4)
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
```

`/guests/delete` is a soft delete (`deleted_at`) and renames the stored email to `deleted+<guest_id>@invalid` so the address can be reused; history in other services stays valid.

---

## 3. MySQL — `property_db` (owner: property-service)

```sql
CREATE DATABASE IF NOT EXISTS property_db CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE property_db;

CREATE TABLE amenities (                         -- controlled vocabulary
  amenity VARCHAR(40) NOT NULL,
  PRIMARY KEY (amenity)
) ENGINE=InnoDB;

CREATE TABLE properties (
  property_id          VARCHAR(48)   NOT NULL,
  host_id              VARCHAR(48)   NOT NULL,                  -- logical FK to user_db.hosts (no cross-service FK)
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
  instant_book         BOOLEAN       NOT NULL DEFAULT FALSE,    -- ours: lets us demo the direct double-booking race
  status               ENUM('DRAFT','ACTIVE','INACTIVE','DELETED') NOT NULL DEFAULT 'ACTIVE',
  rating               DECIMAL(3,2)  NOT NULL DEFAULT 0,        -- maintained by property-rating-updater (from review.created)
  review_count         INT UNSIGNED  NOT NULL DEFAULT 0,
  row_version          INT UNSIGNED  NOT NULL DEFAULT 1,        -- bumps on every listing update
  availability_version INT UNSIGNED  NOT NULL DEFAULT 0,        -- bumps on every availability change (optimistic lock, 13.3)
  created_datetime     DATETIME(3)   NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_datetime     DATETIME(3)   NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (property_id),
  KEY idx_prop_search   (status, city, property_type, nightly_price),   -- main search index (R-9.5)
  KEY idx_prop_rating   (status, city, rating),
  KEY idx_prop_host     (host_id, status),
  FULLTEXT KEY ft_prop_text (title, description),                        -- optional strategy in R-13.8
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

-- Ours (not in professor's entity list): gallery images. Seed images are original SVGs generated locally (ui-spec 12).
CREATE TABLE property_images (
  image_id    VARCHAR(48)  NOT NULL,
  property_id VARCHAR(48)  NOT NULL,
  url         VARCHAR(500) NOT NULL,
  alt_text    VARCHAR(200) NOT NULL,
  position    TINYINT UNSIGNED NOT NULL DEFAULT 0,       -- 0 = primary image
  PRIMARY KEY (image_id),
  UNIQUE KEY uq_img_pos (property_id, position),
  CONSTRAINT fk_img_prop FOREIGN KEY (property_id) REFERENCES properties(property_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE saved_properties (
  guest_id    VARCHAR(48) NOT NULL,                              -- logical FK to user_db.guests
  property_id VARCHAR(48) NOT NULL,
  saved_at    DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (guest_id, property_id),
  KEY idx_saved_prop (property_id),
  CONSTRAINT fk_saved_prop FOREIGN KEY (property_id) REFERENCES properties(property_id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- Professor's "Availability block" entity (R-4.7). Host blocks AND reservation holds are both blocks.
CREATE TABLE availability_blocks (
  availability_id  VARCHAR(48) NOT NULL,
  property_id      VARCHAR(48) NOT NULL,
  start_date       DATE        NOT NULL,
  end_date         DATE        NOT NULL,                          -- exclusive (check-out day)
  status           ENUM('ACTIVE','RELEASED') NOT NULL DEFAULT 'ACTIVE',
  source           ENUM('HOST','RESERVATION') NOT NULL,
  reservation_id   VARCHAR(48) NULL,                              -- set when source = RESERVATION
  updated_datetime DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (availability_id),
  UNIQUE KEY uq_block_reservation (reservation_id),               -- one block per reservation => RESERVE is idempotent
  KEY idx_block_prop (property_id, status, start_date, end_date),
  CONSTRAINT fk_block_prop FOREIGN KEY (property_id) REFERENCES properties(property_id) ON DELETE CASCADE,
  CONSTRAINT chk_block_dates CHECK (end_date > start_date),
  CONSTRAINT chk_block_len   CHECK (DATEDIFF(end_date, start_date) <= 365)
) ENGINE=InnoDB;

-- THE DOUBLE-BOOKING GUARD: one row per occupied night; the primary key makes a second claim impossible.
CREATE TABLE calendar_nights (
  property_id     VARCHAR(48) NOT NULL,
  night           DATE        NOT NULL,
  availability_id VARCHAR(48) NOT NULL,
  PRIMARY KEY (property_id, night),
  KEY idx_nights_block (availability_id),
  CONSTRAINT fk_night_block FOREIGN KEY (availability_id) REFERENCES availability_blocks(availability_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE outbox_events (                                       -- transactional outbox (ADR-004)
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
-- NOTE: 'pet_friendly' is intentionally NOT seeded. It is left out for the live change request (R-13.12): add it without breaking anything.
```

**Search query (what `idx_prop_search` + `PRIMARY KEY (property_id, night)` serve):**

```sql
SELECT p.property_id, p.title, p.nightly_price, p.rating, p.review_count, p.city, p.property_type, p.capacity
FROM properties p
WHERE p.status = 'ACTIVE'
  AND p.city = :city
  AND p.nightly_price BETWEEN :min_price AND :max_price
  AND p.capacity >= :guests
  AND p.rating >= :min_rating
  AND (:ptype IS NULL OR p.property_type = :ptype)
  AND (SELECT COUNT(*) FROM property_amenities a
        WHERE a.property_id = p.property_id AND a.amenity IN (:amenities)) = :n_amenities
  AND NOT EXISTS (SELECT 1 FROM calendar_nights n
                   WHERE n.property_id = p.property_id AND n.night >= :check_in AND n.night < :check_out)
ORDER BY p.rating DESC, p.nightly_price ASC
LIMIT :page_size OFFSET :offset;
```

---

## 4. MySQL — `booking_db` (owner: booking-service API + workers)

```sql
CREATE DATABASE IF NOT EXISTS booking_db CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE booking_db;

CREATE TABLE reservations (
  reservation_id      VARCHAR(48)   NOT NULL,
  property_id         VARCHAR(48)   NOT NULL,
  guest_id            VARCHAR(48)   NOT NULL,
  host_id             VARCHAR(48)   NOT NULL,
  check_in            DATE          NOT NULL,
  check_out           DATE          NOT NULL,                       -- exclusive
  guest_count         TINYINT UNSIGNED NOT NULL,
  price_breakdown     JSON          NOT NULL,                       -- {nights,nightly_price,subtotal,cleaning_fee,service_fee,total,currency}
  booking_datetime    DATETIME(3)   NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  status              ENUM('PENDING','CONFIRMED','DECLINED','REJECTED','CANCELLED','EXPIRED') NOT NULL,
  cancelled_by        ENUM('guest','host') NULL,
  cancellation_reason VARCHAR(500)  NULL,
  guest_message       VARCHAR(1000) NULL,
  idempotency_key     VARCHAR(200)  NOT NULL,                       -- from booking.requested; duplicate request => unique violation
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

CREATE TABLE reservation_status_history (                        -- R-10.6: reconstruct a reservation after a restart
  history_id     BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  reservation_id VARCHAR(48) NOT NULL,
  from_status    VARCHAR(16) NULL,
  to_status      VARCHAR(16) NOT NULL,
  changed_by     VARCHAR(64) NOT NULL,                           -- guest-…, host-…, svc-booking-worker, system
  reason         VARCHAR(500) NULL,
  trace_id       VARCHAR(80) NOT NULL,
  changed_at     DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (history_id),
  KEY idx_hist_res (reservation_id, changed_at),
  CONSTRAINT fk_hist_res FOREIGN KEY (reservation_id) REFERENCES reservations(reservation_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE ai_approvals (                                      -- local replica of ai.results.approval (guard for AI-originated bookings, R-7.36)
  task_id                 VARCHAR(48) NOT NULL,
  approval_id             VARCHAR(48) NOT NULL,
  decision                ENUM('APPROVED_AS_IS','EDITED','REJECTED') NOT NULL,
  recommended_property_id VARCHAR(48) NOT NULL,
  decided_by              VARCHAR(64) NOT NULL,
  decided_at              DATETIME(3) NOT NULL,
  PRIMARY KEY (task_id)
) ENGINE=InnoDB;

CREATE TABLE waitlist_entries (                                  -- Extension E1
  waitlist_id      VARCHAR(48) NOT NULL,
  property_id      VARCHAR(48) NOT NULL,
  guest_id         VARCHAR(48) NOT NULL,
  guest_count      SMALLINT NOT NULL,
  check_in         DATE NOT NULL,
  check_out        DATE NOT NULL,
  status           ENUM('WAITING','OFFERING','OFFERED','ACCEPTED','RELEASING','EXPIRED','LEFT') NOT NULL DEFAULT 'WAITING',
  joined_at        DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  offer_expires_at DATETIME(3) NULL,
  trace_id         VARCHAR(48) NULL,
  offer_reservation_id VARCHAR(48) NULL,
  offer_triggered_by_reservation_id VARCHAR(48) NULL,
  offer_trace_id   VARCHAR(48) NULL,
  offer_release_target ENUM('LEFT','EXPIRED') NULL,
  offer_release_reason ENUM('OFFER_TIMEOUT','DATES_TAKEN') NULL,
  accept_idempotency_key VARCHAR(100) NULL,
  accepted_at      DATETIME(3) NULL,
  PRIMARY KEY (waitlist_id),
  UNIQUE KEY uq_wait_entry (property_id, guest_id, check_in, check_out),
  UNIQUE KEY uq_waitlist_offer_reservation (offer_reservation_id),
  UNIQUE KEY uq_waitlist_accept_idempotency (guest_id, accept_idempotency_key),
  KEY idx_wait_queue (property_id, check_in, check_out, status, joined_at),
  KEY idx_waitlist_offer_expiry (status, offer_expires_at),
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
```

The "host cancellation needs a reason" rule is enforced **twice**: by the service (clean 422 error) and by the `chk_res_host_cancel_reason` CHECK constraint (last line of defence).

### 4.1 Reservation state machine (rules G5)

```
                 worker validates                 host approves (RESERVE ok)
   (request) ───────────────────► PENDING ───────────────────────────────► CONFIRMED ──┐
        │  (instant_book + RESERVE ok) ─────────────────────────────────────► CONFIRMED │
        │  dates/capacity/inactive                  │ host declines / conflict           │ guest cancels (≥ 48 h before check-in)
        └────────────► REJECTED                     ▼                                    │ host cancels (reason required, any time)
                                                DECLINED                               ▼
                                                PENDING ── guest cancels ──► CANCELLED ◄─┘
                                                PENDING ── 48 h no response ─► EXPIRED   (stretch)
```

| From | To | Trigger | Side effects (same booking_db transaction unless noted) |
|---|---|---|---|
| — | PENDING | worker accepts `booking.requested` | row + history + outbox `booking.pending` |
| — | REJECTED | worker: property missing/inactive, capacity, `QUERY` says dates unavailable, invalid AI approval | row + history + outbox `booking.rejected` |
| — | CONFIRMED | instant-book property and `HOLD/RESERVE` succeeds | row + history + outbox `booking.approved` |
| PENDING | CONFIRMED | `/bookings/approve` and RESERVE succeeds | update (`row_version` check) + history + auto-decline overlapping PENDING + outbox |
| PENDING | DECLINED | `/bookings/decline`, or auto when another reservation takes the dates | update + history + outbox `booking.declined` |
| PENDING / CONFIRMED | CANCELLED | `/bookings/cancel` | update + history + outbox `booking.cancelled`; RELEASE nights if CONFIRMED |

Cancellation window: guest may cancel CONFIRMED until `CANCELLATION_WINDOW_HOURS` (default **48**) before check-in; host may cancel CONFIRMED any time but must give a reason. These are constants in one config module (so the live change request "change cancellation rules" touches one place — see 9).

---

## 5. Double-booking prevention (R-13.1, R-10.5) — design summary

**Invariant:** no two ACTIVE availability blocks may cover the same night of the same property. It is enforced by `calendar_nights PRIMARY KEY (property_id, night)`.

**Reserve operation (property-service, one MySQL transaction):**
1. `SELECT … FROM availability_blocks WHERE reservation_id = :rid` — if an ACTIVE block exists → return success (idempotent).
2. `INSERT INTO availability_blocks (…, source='RESERVATION', reservation_id)`.
3. `INSERT INTO calendar_nights (property_id, night, availability_id)` for every night in `[check_in, check_out)` (one multi-row insert).
4. Any duplicate-key error ⇒ **rollback** ⇒ HTTP 409 `DATES_UNAVAILABLE` (with the conflicting nights).
5. `UPDATE properties SET availability_version = availability_version + 1` ; outbox `availability.updated`; commit.

**Two layers:** Kafka key `property_id` already serialises `booking.requested` per property (fewer collisions), but the **database constraint is the actual guarantee** — it still holds for concurrent REST approvals, for multiple worker instances, and for application bugs.

**Cross-service ordering (saga-lite, ADR-003):** booking-service calls RESERVE **first**, then commits `CONFIRMED` in its own transaction. Crash analysis:

| Crash point | State left behind | Recovery | Safe? |
|---|---|---|---|
| Before RESERVE | nothing | Kafka redelivers (worker) / host retries (REST) | ✅ |
| After RESERVE, before reservation commit | nights held, reservation still PENDING/absent | Retry re-runs RESERVE → idempotent ("already reserved by this reservation") → continues | ✅ (worst case: dates temporarily unavailable) |
| After reservation commit, before offset commit | reservation CONFIRMED + `processed_events` row | Redelivery → `processed_events` hit → skip, commit offset | ✅ |
| After commit, before outbox publish | outbox row unpublished | Relay publishes later (at-least-once; consumers dedupe) | ✅ |
| RESERVE ok, reservation commit fails (a database error) | nights held, reservation still PENDING | **The hold is kept.** The host's retry runs RESERVE again (idempotent) and commits. The nights are freed only when the reservation can never be confirmed: it was cancelled or declined in the meantime (approve notices this and releases; decline and cancel also free a PENDING one's leftover hold). Releasing straight after a failed commit would make the retry impossible, because the real ledger never lets a released `reservation_id` reserve again (found by the end-to-end test on the real property-service). A hold nobody retries stays until the optional reaper | ✅ never double-booked; a stranded hold is over-restrictive, not unsafe |

**Availability update conflicts (R-13.3):** host `BLOCK`/`UNBLOCK` use the same tables. *Detection:* optional `expected_version` compared with `properties.availability_version` inside the transaction (`UPDATE … WHERE availability_version = :v`) plus the night-level primary key. *Winner:* first committed wins; the loser gets 409 with the current version and must re-read. *Merge:* operations on disjoint date ranges both succeed (no `expected_version` supplied ⇒ night-level check only). A BLOCK overlapping a CONFIRMED reservation is rejected (host must cancel the reservation, with reason). *Stale reads:* search/availability cache may be ≤ TTL stale, but RESERVE is authoritative, so a stale read can never produce a double booking — it can only produce a 409 at booking time.

---

## 6. MongoDB — database `rental_mongo` (creation script `databases/mongodb/001_init.js`)

```javascript
// NOTE: the executable, idempotent version of this script is databases/mongodb/001_init.js (it uses a collMod-based `ensure()`
// helper and `const rdb = db.getSiblingDB('rental_mongo')`). The listing below is the design reference; if they differ, the script wins.
const rdb = db.getSiblingDB('rental_mongo');   // (design-doc snippet uses `rdb.` below where it says `db.`)

db.createCollection('reviews', { validator: { $jsonSchema: {
  bsonType: 'object',
  required: ['review_id','reservation_id','property_id','guest_id','host_id','rating','review_text','created_datetime'],
  properties: {
    review_id:        { bsonType: 'string' },
    reservation_id:   { bsonType: 'string' },
    property_id:      { bsonType: 'string' },
    guest_id:         { bsonType: 'string' },
    host_id:          { bsonType: 'string' },
    rating:           { bsonType: 'int', minimum: 1, maximum: 5 },
    review_text:      { bsonType: 'string', maxLength: 4000 },
    created_datetime: { bsonType: 'date' },
    response_text:    { bsonType: ['string','null'], maxLength: 2000 },
    response_datetime:{ bsonType: ['date','null'] },
    categories:       { bsonType: 'object' },      // flexible: {cleanliness:5, accuracy:4, …}
    flags:            { bsonType: 'array', items: { bsonType: 'string' } } // e.g. ["cleanliness_complaint"] (used by Risk agent)
  }}}});
db.reviews.createIndex({ review_id: 1 }, { unique: true });
db.reviews.createIndex({ reservation_id: 1 }, { unique: true });                // one review per reservation
db.reviews.createIndex({ property_id: 1, created_datetime: -1 });
db.reviews.createIndex({ host_id: 1, created_datetime: -1 });

db.createCollection('reservation_facts');                                       // review-service local replica of booking.approved/cancelled
db.reservation_facts.createIndex({ reservation_id: 1 }, { unique: true });

// One scalar guest/host pair per property (null means a general conversation).
// Existing installations: stop messaging writers, then run services/messaging-service's app.migrate.
db.createCollection('threads');
db.threads.createIndex({ thread_id: 1 }, { unique: true });
db.threads.createIndex({ 'participants.user_id': 1, last_message_at: -1 });
db.threads.createIndex({ guest_id: 1, host_id: 1, property_id: 1 }, { unique: true, name: 'guest_host_property' });

// Each message also stores its validated event and published flag atomically for the Kafka relay.
// message_clock on the thread allocates unique milliseconds for timestamp-only pagination.
db.createCollection('messages', { validator: { $jsonSchema: {
  bsonType: 'object',
  required: ['message_id','thread_id','sender_id','receiver_id','timestamp','message_text','delivery_status'],
  properties: {
    message_id: { bsonType: 'string' }, thread_id: { bsonType: 'string' },
    sender_id: { bsonType: 'string' }, receiver_id: { bsonType: 'string' },
    timestamp: { bsonType: 'date' }, message_text: { bsonType: 'string', maxLength: 4000 },
    delivery_status: { enum: ['SENT','DELIVERED','READ'] } }}}});
db.messages.createIndex({ message_id: 1 }, { unique: true });
db.messages.createIndex({ thread_id: 1, timestamp: 1 });
db.messages.createIndex({ sender_id: 1, client_message_id: 1 }, { unique: true, partialFilterExpression: { client_message_id: { $type: 'string' } } });
db.messages.createIndex({ published: 1, timestamp: 1 });
// thread document: { thread_id, guest_id, host_id, property_id (null = a general conversation), reservation_id (null if none),
//   participants: [{user_id, role}] (exactly one guest and one host), created_datetime,
//   message_clock (date: the last message timestamp handed out; each new message takes max(now, clock + 1 ms), so timestamps
//   are unique per thread and the timestamp-only "before" paging loses no ties) }.
//   guest_id, host_id and property_id together are the unique key, so a host can talk to many guests about one property.
//   `last_message_at` is not written by messaging-service (inbox order comes from the latest message), so that index is unused.
// message document: { message_id, thread_id, sender_id, receiver_id, timestamp (date), message_text (1-4000 characters),
//   delivery_status (SENT when stored, READ when the receiver lists it; DELIVERED is reserved and not set today),
//   client_message_id (optional: a retry with the same sender and id returns the stored message; the same id with other text
//   is refused with 409), event (the validated message.sent envelope, stored in the same insert as the message),
//   published (false until the relay has sent `event` to Kafka; the relay only flips this flag and never rewrites the message) }.

// ---- observability / analytics ----
db.createCollection('event_log');             // every Kafka message seen by analytics-logger (+ DLQ)
db.event_log.createIndex({ idempotency_key: 1, topic: 1 }, { unique: true });      // natural dedupe
db.event_log.createIndex({ trace_id: 1, timestamp: 1 });
db.event_log.createIndex({ topic: 1, timestamp: -1 });
db.event_log.createIndex({ event_type: 1, timestamp: -1 });
db.event_log.createIndex({ 'payload.property_id': 1, timestamp: -1 });
db.event_log.createIndex({ 'payload.host_id': 1, timestamp: -1 });
db.event_log.createIndex({ 'payload.guest_id': 1, timestamp: -1 });

db.createCollection('step_log');              // service-level steps: latency, retries, errors (R-8.6)
db.step_log.createIndex({ trace_id: 1, timestamp: 1 });
db.step_log.createIndex({ service: 1, status: 1, timestamp: -1 });
db.step_log.createIndex({ timestamp: 1 }, { expireAfterSeconds: 60*60*24*14 });    // 14-day TTL

// ---- AI ----
db.createCollection('property_pools');        // frozen snapshot of the candidate properties the agents see (isolation + reproducibility)
db.property_pools.createIndex({ pool_id: 1 }, { unique: true });
db.property_pools.createIndex({ trace_id: 1 });

db.createCollection('property_features');     // "feature store lite": per-property risk/quality signals the agents read (written by the ai-features worker from booking and review events; the seed script fills in only for demo pools)
db.property_features.createIndex({ property_id: 1 }, { unique: true });
db.property_features.createIndex({ host_id: 1 });
// doc (what the risk agent reads, US-27): { property_id, host_id, host_cancel_rate (0-1), host_stay_count,
//        cleanliness_complaint_rate (0-1), cleanliness_review_count, response_rate (percent 0-100, as hosts.response_rate),
//        response_time (median minutes, as hosts.response_time), source, updated_datetime }
//        + response_sample_count (requests the response figures rest on; fewer than 5 is INSUFFICIENT_DATA), computed_at.
//        Rates with fewer than 5 observations are INSUFFICIENT_DATA, not clear. The `ai-features` worker (python -m
//        app.features.run) computes these from booking.pending/approved/declined/cancelled and review.created and marks
//        them source "computed-from-events"; it replaces "synthetic-seed" documents and never touches other sources.
//        `python -m app.agents.seed_features POOL_ID` (source "synthetic-seed") remains only for demo pools with no history.
db.createCollection('feature_reservations');  // the worker's own facts, one per reservation: { reservation_id, host_id, property_id,
db.feature_reservations.createIndex({ reservation_id: 1 }, { unique: true });  //   requested_at, decision, decided_at, instant_book,
db.feature_reservations.createIndex({ host_id: 1 });                           //   reason_code, cancelled_by, previous_status }
db.createCollection('feature_reviews');       // one per review: { review_id, property_id, host_id, rating, complaint, created_at }
db.feature_reviews.createIndex({ review_id: 1 }, { unique: true });
db.feature_reviews.createIndex({ property_id: 1 });

db.createCollection('ai_tasks');
db.ai_tasks.createIndex({ task_id: 1 }, { unique: true });
db.ai_tasks.createIndex({ trace_id: 1 }, { unique: true });
db.ai_tasks.createIndex({ guest_id: 1, created_datetime: -1 });
db.ai_tasks.createIndex({ state: 1, updated_datetime: -1 });

db.createCollection('ai_plans');
db.ai_plans.createIndex({ plan_id: 1 }, { unique: true });
db.ai_plans.createIndex({ trace_id: 1 });

db.createCollection('debate_messages');       // EVERY message on ai.requests / debate.round.* / ai.results (written only by ai-recorder)
db.debate_messages.createIndex({ idempotency_key: 1 }, { unique: true });
db.debate_messages.createIndex({ trace_id: 1, timestamp: 1 });
db.debate_messages.createIndex({ task_id: 1, round: 1, event_type: 1 });
db.debate_messages.createIndex({ event_type: 1, timestamp: -1 });                  // dashboard aggregations (votes, challenges)

db.createCollection('approvals');             // human decisions (R-7.21)
db.approvals.createIndex({ approval_id: 1 }, { unique: true });
db.approvals.createIndex({ task_id: 1 }, { unique: true });
db.approvals.createIndex({ decision: 1, decided_at: -1 });

db.createCollection('feedback');              // R-7.5.4 feedback history
db.feedback.createIndex({ trace_id: 1 });
db.feedback.createIndex({ decision: 1, created_datetime: -1 });

db.createCollection('agent_versions');
db.agent_versions.createIndex({ version_id: 1 }, { unique: true });
db.agent_versions.createIndex({ agent: 1, status: 1 });
db.agent_versions.createIndex({ agent: 1 }, { unique: true, partialFilterExpression: { status: 'ACTIVE' } });

db.createCollection('eval_requests');         // 50 benchmark requests (+ labels A, B, adjudicated)
db.eval_requests.createIndex({ request_id: 1 }, { unique: true });
db.createCollection('eval_runs');             // one document per (request, configuration) run + metrics
db.eval_runs.createIndex({ config: 1, request_id: 1 }, { unique: true });
```

### 6.1 Sample documents

```json
// reviews
{ "review_id":"review-0a1b…", "reservation_id":"reservation-52c1…", "property_id":"property-91ab…",
  "guest_id":"guest-3a7b…", "host_id":"host-77de…", "rating":2,
  "review_text":"Kitchen was dirty on arrival and the host took a day to reply.",
  "created_datetime":"2026-10-03T21:14:00Z", "response_text":null,
  "categories":{"cleanliness":1,"communication":2}, "flags":["cleanliness_complaint","slow_host"] }

// debate_messages  (a Round-0 opinion)
{ "idempotency_key":"debate.round.0.opinion-task-5e…-matcher", "trace_id":"trace-8f1c…", "task_id":"task-5e…",
  "round":0, "topic":"debate.round.0", "event_type":"debate.round.0.opinion", "producer":"agent-matcher",
  "kafka_partition":1, "kafka_offset":17, "timestamp":"2026-11-16T18:31:02.100Z",
  "payload":{ "agent":"matcher","agent_version":"matcher-v1","top1":"property-91ab…","confidence":0.82,
              "ranking":[{"property_id":"property-91ab…","score":0.91,"factors":{"price_fit":0.95,"amenity_fit":1.0,"rating_fit":0.9}}] } }

// ai_tasks
{ "task_id":"task-5e…", "trace_id":"trace-8f1c…", "guest_id":"guest-3a7b…",
  "request_text":"Two nights in San Jose for two, under $250, parking and a kitchen, rating 4.5+",
  "requirements":{…}, "pool_id":"pool-02…", "plan_id":"plan-77…", "state":"AWAITING_APPROVAL",
  "state_history":[{"state":"WAITING","at":"…"},{"state":"PLANNING","at":"…"},{"state":"IN_DEBATE","at":"…"},{"state":"AWAITING_APPROVAL","at":"…"}],
  "missing_agents":[], "result_message_id":"…", "created_datetime":"…", "updated_datetime":"…" }
```

---

## 7. Indexing plan (R-9.5, R-13.8)

| Index | Serves | Experiment |
|---|---|---|
| `properties(status, city, property_type, nightly_price)` | main search | **R-9.5:** run the same 5 search workloads with this index dropped vs present; save `EXPLAIN ANALYZE` |
| `properties(status, city, rating)` | rating sort/filter | same |
| `property_amenities(amenity, property_id)` | amenity filters | same |
| `calendar_nights PK (property_id, night)` | availability `NOT EXISTS` + double-booking guard | — |
| `reservations(property_id, status, check_in)` | host views by property, overlap checks | — |
| `reservations(guest_id, booking_datetime)` / `(host_id, status, booking_datetime)` | booking history / host inbox | — |
| `reservations UNIQUE(idempotency_key)` | duplicate request prevention | — |
| `event_log(trace_id, timestamp)` | trace filter on dashboards | — |
| `debate_messages(task_id, round, event_type)` | debate reconstruction | — |

**Search strategies for R-13.8 (same dataset, same workload):** (A) MySQL indexed query, (B) MySQL **without** the composite indexes (R-9.5 control), (C) Redis-cached (A + cache-aside). Optional (D) MySQL FULLTEXT for keyword queries.

---

## 8. Consistency across services

| Denormalised / replicated data | Source of truth | How kept consistent |
|---|---|---|
| `guests.saved_properties_count` | `saved_properties` (property_db) | `property.saved` → `user-counter` (idempotent via `processed_events`) |
| `guests.booking_count` | `reservations` (booking_db) | `booking.approved` / `booking.cancelled` → `user-counter` |
| `properties.rating`, `review_count` | `reviews` (Mongo) | `review.created` → `property-rating-updater` applies a running average in one transaction with its `processed_events` row: `rating = ROUND((rating*review_count + :new_rating)/(review_count+1), 2)`, `review_count = review_count+1` (idempotent, so a duplicate event cannot double-count). A nightly check script compares against Mongo to prove consistency |
| `reservation_facts` (review-service) | `reservations` | `booking.approved/cancelled` → `review-reservation-facts` |
| `ai_approvals` (booking_db) | `approvals` (Mongo) | `ai.results.approval` → `booking-ai-approvals` |

All are **eventually consistent** (typically < 1 s); none is used for a correctness decision except `ai_approvals` (which fails closed: no row ⇒ booking from AI rejected with `INVALID_AI_APPROVAL`).

---

## 9. Migration strategy

- `databases/mysql/<schema>/V001__init.sql`, `V002__…sql` … plain SQL, applied in order by `scripts/migrate.py`, recorded in a `schema_migrations(version, applied_at)` table per schema. Mongo scripts are idempotent (`createCollection` guarded, `createIndex` is idempotent).
- Compose runs the init scripts on first start (`/docker-entrypoint-initdb.d`) and `migrate.py` on every start.
- **Live-change drill (R-13.12):** the steps that match the code today are in [change-impact.md](change-impact.md); the original sketch follows and is partly out of date (the amenity list is a `Literal` in property-service, not read from the table, and there is no `scripts/migrate.py`). Example "add pet-friendly filter" = (1) `V00N__add_pet_friendly.sql` inserts `pet_friendly` into `amenities`; (2) search accepts it in `amenities[]` (no code change if validation reads the table); (3) cache namespace bump; (4) seed some listings; (5) test + dashboard label. Example "change cancellation rules" = edit `CANCELLATION_WINDOW_HOURS` / policy function in `booking-service/rules.py`, update tests, no schema change.

## 10. Sample rows

`scripts/seed/` (S0–S2) generates ≥200 properties, hosts, guests, reservations and reviews with seeded tensions (cheap-but-risky listings, hidden gems with few reviews). Minimal examples:

```sql
INSERT INTO hosts(host_id,name,email,verification_status,response_rate,response_time,host_since,access_level)
VALUES ('host-0001','Maria Lopez','maria@example.test','VERIFIED',96.50,25,'2022-04-01','VERIFIED');

INSERT INTO properties(property_id,host_id,title,description,property_type,address_line,city,state,capacity,bedrooms,bathrooms,nightly_price,cleaning_fee,instant_book,rating,review_count)
VALUES ('property-0001','host-0001','Sunny 1BR near Santana Row','Walkable, quiet, parking included.','APARTMENT','100 Example St','San Jose','CA',3,1,1.0,189.00,45.00,TRUE,4.7,63);

INSERT INTO property_amenities VALUES ('property-0001','kitchen'),('property-0001','parking'),('property-0001','wifi');
```

---

## 11. Schema diagrams (R-3.10)

Drawn from the DDL in sections 2 to 4 and `databases/mysql/*.sql`, and the collections in `databases/mongodb/001_init.js`. Only keys and the columns that carry a relationship are shown; the full column lists are in the DDL above. A solid line is a foreign key enforced by MySQL. A dotted line is a logical link: the two tables are in different schemas (one database user per service, so no cross-service foreign key) or the id is checked by the service, not by the database. Infrastructure tables that every schema has (`outbox_events`, `processed_events`, `api_idempotency`) are left out.

### 11.1 MySQL: `user_db`, `property_db`, `booking_db`

```mermaid
erDiagram
  hosts ||..o{ properties : "owns (logical, host_id)"
  guests ||..o{ saved_properties : "saves (logical, guest_id)"
  guests ||..o{ reservations : "requests (logical, guest_id)"
  hosts ||..o{ reservations : "decides (logical, host_id)"
  properties ||--o{ property_amenities : "has"
  amenities ||--o{ property_amenities : "names"
  properties ||--o{ property_images : "shows"
  properties ||--o{ saved_properties : "saved as"
  properties ||--o{ availability_blocks : "blocked by"
  availability_blocks ||--o{ calendar_nights : "covers"
  properties ||..o{ reservations : "booked for (logical, property_id)"
  availability_blocks ||..o| reservations : "reserved by (logical, reservation_id)"
  reservations ||--o{ reservation_status_history : "changes"
  reservations ||..o| waitlist_entries : "offered as (logical, offer_reservation_id)"

  guests {
    varchar guest_id PK
    varchar email UK
    json preferences
    int saved_properties_count
    int booking_count
  }
  hosts {
    varchar host_id PK
    varchar email UK
    enum verification_status
    decimal response_rate
    int response_time
  }
  credentials {
    enum role PK
    varchar user_id PK
    varchar email UK
  }
  properties {
    varchar property_id PK
    varchar host_id "logical FK to hosts"
    enum property_type
    varchar city "idx_prop_search"
    decimal nightly_price
    decimal rating
    int availability_version
  }
  amenities {
    varchar amenity PK
  }
  property_amenities {
    varchar property_id PK, FK
    varchar amenity PK, FK
  }
  property_images {
    int image_id PK
    varchar property_id FK
  }
  saved_properties {
    varchar guest_id PK
    varchar property_id PK, FK
  }
  availability_blocks {
    varchar availability_id PK
    varchar property_id FK
    varchar reservation_id UK "one block per reservation"
    date start_date
    date end_date
  }
  calendar_nights {
    varchar property_id PK, FK
    date night PK "double-booking guard"
    varchar availability_id FK
  }
  reservations {
    varchar reservation_id PK
    varchar property_id "logical"
    varchar guest_id "logical"
    varchar host_id "logical"
    enum status
    varchar idempotency_key UK
    varchar trace_id
  }
  reservation_status_history {
    bigint history_id PK
    varchar reservation_id FK
  }
  ai_approvals {
    varchar task_id PK "copy of the guest decision"
  }
  waitlist_entries {
    varchar waitlist_id PK
    varchar property_id "logical"
    varchar guest_id "logical"
    varchar offer_reservation_id UK
  }
```

`calendar_nights PRIMARY KEY (property_id, night)` is what makes a second booking of the same night impossible (section 5). `ai_approvals` is read by the booking worker to refuse an AI-originated booking without a human approval (R-7.36); it has no foreign key because the approval is made in the AI service.

### 11.2 MongoDB: `rental_mongo`

Collections are joined by id in the services, never by the database.

```mermaid
erDiagram
  reviews ||..o| reservation_facts : "reservation_id"
  threads ||--o{ messages : "thread_id"
  ai_tasks ||..|| property_pools : "pool_id, trace_id"
  ai_tasks ||..o| ai_plans : "trace_id"
  ai_tasks ||..o{ debate_messages : "task_id, trace_id"
  ai_tasks ||..o| approvals : "task_id"
  ai_tasks ||..o{ feedback : "trace_id"
  ai_tasks ||..o{ event_log : "trace_id"
  ai_tasks ||..o{ step_log : "trace_id"
  property_pools }o..o{ property_features : "property_id"
  agent_versions ||..o{ debate_messages : "agent_version on each opinion"
  eval_requests ||..o{ eval_runs : "request_id"

  reviews {
    string review_id UK
    string reservation_id UK "one review per reservation"
    string property_id
    int rating
    string response_text
  }
  reservation_facts {
    string reservation_id UK
  }
  threads {
    string thread_id UK
    string guest_id "unique with host_id and property_id"
    string host_id
    string property_id
  }
  messages {
    string message_id UK
    string thread_id
    string sender_id
    enum delivery_status
  }
  event_log {
    string idempotency_key UK "with topic"
    string trace_id
    string topic
  }
  step_log {
    string trace_id
    string service
    date timestamp "14-day TTL"
  }
  property_features {
    string property_id UK
    float host_cancel_rate
    float cleanliness_complaint_rate
  }
  property_pools {
    string pool_id UK
    string trace_id
  }
  ai_tasks {
    string task_id UK
    string trace_id UK
    string state
  }
  ai_plans {
    string plan_id UK
    string trace_id
  }
  debate_messages {
    string idempotency_key UK
    string trace_id
    string task_id
    int round
  }
  approvals {
    string approval_id UK
    string task_id UK "one decision per task"
    string decision
  }
  feedback {
    string trace_id
    string decision
  }
  agent_versions {
    string version_id UK
    string agent
    string status "ACTIVE, CANDIDATE, REJECTED, ROLLED_BACK"
  }
  eval_requests {
    string request_id UK
  }
  eval_runs {
    string config PK
    string request_id PK "unique with config"
  }
```

`trace_id` is the one id that follows a request through the event log, the step log and every AI collection (R-8.6, R-8.7).
