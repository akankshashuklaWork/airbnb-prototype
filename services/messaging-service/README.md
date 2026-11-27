# Messaging service (US-04 backend)

The five REST endpoints in the API specification now store guest–host conversations and messages in MongoDB. User-service JWTs identify callers. Only the two participants can read or send; `/threads/byUser` accepts only the signed-in user's ID. Opening a thread verifies the other account and any supplied property/reservation through the existing services.

## Run locally

From the repository root, install `requirements-dev.txt` and start MongoDB and Kafka with `docker compose up -d --wait mongo kafka`. Create topics with `python scripts/create_topics.py` if needed. Start user-service on 8001, property-service on 8002, and booking-service on 8003 for account and stay validation.

```bash
cd services/messaging-service
export PYTHONPATH=../../shared/event-contracts/src:../../shared/platform/src:../../shared/api-contract/src
# JWT_SECRET must match user-service. Use your local environment, never commit a real secret.
python -m app.migrate
python -m uvicorn app.main:create_messaging_app --factory --port 8004
```

Environment variables: `JWT_SECRET`, `MONGO_URL` (default `mongodb://127.0.0.1:27017`), `MONGO_DB` (`rental_mongo`), `KAFKA_BOOTSTRAP` (`127.0.0.1:9092`), `USER_URL`, `PROPERTY_URL`, and `BOOKING_URL` (the local ports above).

Stop messaging writers before running the migration. It validates existing participants, fills scalar guest/host keys, builds the correct unique pair/property index, then removes the old multikey index. It preserves messages and conversations and stops on malformed or duplicate records; it does not merge or delete them. Startup refuses the legacy index until migration succeeds. For fresh databases, `databases/mongodb/001_init.js` already declares the correct index. This corrects the original index, which prevented a second guest from contacting the same host about the same property; the database-design change requires team review before merging.

## Persistence and delivery

- The same guest/host pair and property share one conversation; omitting the property opens a general conversation. A supplied reservation must match the participants and property.
- Supply a stable `client_message_id` on sends. Retrying the same ID/content returns the same message with `Idempotent-Replay: true`; reusing it for another thread or text returns 409. IDs are scoped to the sender. Without an ID, each send creates a new message.
- `SENT` means persisted. Listing messages as the receiver marks only returned incoming messages `READ`; listing your own outgoing messages does not mark them read. `DELIVERED` is reserved for the future gateway acknowledgment.
- Listing returns the latest 50 messages in ascending timestamp order. Use the oldest returned `timestamp` as `before` for an older page. Mongo allocates distinct millisecond timestamps within a thread so this cursor has no timestamp ties.
- The message and its validated `message.sent` envelope are saved in one document. The app's background relay publishes pending events and retries after failures or restart. Kafka outages still allow persisted messages; `/ready` checks the Mongo dependency needed to accept and read them. Events contain IDs, roles and property context, not message text.
- Publication is at least once: a crash after Kafka accepts an event but before Mongo records success can produce a duplicate. Consumers must deduplicate the stable envelope key. Publishing never overwrites read state.

The REST backend is the first part of US-04. The plain messaging page, gateway push (US-23), and receiver-UI p95 latency measurement over 50 messages remain unverified. The responsive inbox is US-48. Do not mark the full story complete from these backend tests alone.

## Verify

From the repository root:

```bash
python -m pytest services/messaging-service/tests -q
python -m pytest tests/unit -q
ruff check .
```

Tests create uniquely named Mongo databases and remove only those databases afterward. The Kafka check publishes to `message.sent`, uses a unique consumer group and leaves existing topic data intact. Mongo defaults to port 27017 here; set `MONGO_URL` if your laptop uses another port. Unreachable infrastructure is reported as a skip locally; the existing CI service-test runner treats infrastructure skips as failures. Upstream lookup cases use controlled HTTP responses; the Mongo and Kafka checks use real services. Private logs and workflow notes are stored outside Git.
