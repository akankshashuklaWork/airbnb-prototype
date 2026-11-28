# Guest reviews and host replies

The four review routes in the API specification persist reviews and host replies in MongoDB. Guests may review their own confirmed reservation on or after its checkout date, using UTC calendar days. The service forwards the guest's JWT and trace ID to booking-service before accepting a review. A host reply checks current property ownership through property-service.

## Run locally

Install the repository's `requirements-dev.txt`, start MongoDB and Kafka, initialize MongoDB with `databases/mongodb/001_init.js`, and create the shared Kafka topics. Booking-service and property-service must be available for authorization lookups.

```bash
cd services/review-service
export PYTHONPATH=../../shared/event-contracts/src:../../shared/platform/src:../../shared/api-contract/src
python -m uvicorn app.main:create_review_app --factory --port 8005
```

Configuration: `JWT_SECRET` must match user-service; `MONGO_URL` defaults to `mongodb://127.0.0.1:27017`, `MONGO_DB` to `rental_mongo`, `KAFKA_BOOTSTRAP` to `127.0.0.1:9092`, `BOOKING_URL` to `http://127.0.0.1:8003`, and `PROPERTY_URL` to `http://127.0.0.1:8002`.

## Persistence and public reads

Mongo's unique reservation index permits exactly one review per reservation, including concurrent requests. A duplicate returns `409 ALREADY_REVIEWED`. The first authorized host response wins an atomic conditional update; later responses return `409 ALREADY_RESPONDED`.

Each write saves its validated event atomically in the same review document. Creation and response have independent outbox slots, so replying while Kafka is unavailable cannot discard the creation event. The background relay validates each saved envelope, waits for broker acknowledgment, then marks only that event as published. Delivery is at least once: a crash between acknowledgment and marking can replay the original event with its original idempotency key. Consumers must deduplicate that key. Kafka failure leaves accepted reviews readable and events pending; readiness checks MongoDB.

`/reviews/get` and `/reviews/byProperty` are public. The property list defaults to 20 rows per page, accepts `page_size` up to 50, and sorts newest first with a stable review-ID tie breaker. `min_rating` filters list rows and pagination totals. Its top-level `summary: {count, average}` always describes all reviews of the property, calculated directly by Mongo aggregation without incremental rounding. An existing property with no reviews has count and average zero. Reviews remain readable if the property is later deleted; property existence is checked only when there are no persisted reviews. Internal event metadata and flags are excluded from public output.

Eligibility is authoritative when booking-service returns the reservation. Booking cancellation and Mongo insertion are separate operations, so a cancellation racing after that read is not coordinated by a distributed transaction.

## Verify

From the repository root:

```bash
python -m pytest services/review-service/tests -q
python -m ruff check services/review-service
```

Tests create UUID-named Mongo databases, load the frozen review validator from the initialization script, and remove only their own databases. They cover concurrent creates/replies, authorization and upstream failures, paging and exact aggregates, and durable event replay after publication failures. An unreachable MongoDB is reported as a skip locally; the service-test runner treats infrastructure skips as failures. Real Kafka delivery and property-rating updates are covered by the integration pipeline test.
