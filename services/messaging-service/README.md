# Guest–host messaging (US-04)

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

**An existing database (every one created before this change, including a developer's local one) needs the migration once: from the repository root run `make mongo-migrate`; it is safe to repeat. Until it has run, the service refuses to start and says so.** Stop messaging writers before running the migration. It validates existing participants, fills scalar guest/host keys, builds the correct unique pair/property index, then removes the old multikey index. It preserves messages and conversations and stops on malformed or duplicate records; it does not merge or delete them. Startup refuses the legacy index until migration succeeds. For fresh databases, `databases/mongodb/001_init.js` already declares the correct index. This corrects the original index, which prevented a second guest from contacting the same host about the same property; the database-design change requires team review before merging.

## Persistence and delivery

- The same guest/host pair and property share one conversation; omitting the property opens a general conversation. A supplied reservation must match the participants and property.
- Supply a stable `client_message_id` on sends. Retrying the same ID/content returns the same message with `Idempotent-Replay: true`; reusing it for another thread or text returns 409. IDs are scoped to the sender. Without an ID, each send creates a new message.
- `SENT` means persisted. Listing messages as the receiver marks only returned incoming messages `READ`; listing your own outgoing messages does not mark them read. `DELIVERED` is reserved for the future gateway acknowledgment.
- Listing returns the latest 50 messages in ascending timestamp order. Use the oldest returned `timestamp` as `before` for an older page. Mongo allocates distinct millisecond timestamps within a thread so this cursor has no timestamp ties.
- The message and its validated `message.sent` envelope are saved in one document. The app's background relay publishes pending events and retries after failures or restart. Kafka outages still allow persisted messages; `/ready` checks the Mongo dependency needed to accept and read them. Events contain IDs, roles and property context, not message text.
- Publication is at least once: a crash after Kafka accepts an event but before Mongo records success can produce a duplicate. Consumers must deduplicate the stable envelope key. Publishing never overwrites read state.

## Messaging screen and live updates

The frontend routes `/messages`, `/messages/new` and `/messages/:threadId` use these real APIs. Guests select a listing to contact its host; hosts search public guest profiles. Existing conversations show the participant's name, listing context, unread counts, message timestamps and sent/read status. The desktop inbox has a list and conversation; a phone shows one view at a time with a back link. Message history supports older pages. A failed send keeps the draft and reuses its client message ID on retry, including when the first response was lost after persistence.

Run [realtime-gateway](../realtime-gateway/README.md) on port 8008 with the same JWT secret. A `message.sent` event travels through Kafka to the receiver's own user channel; the screen then fetches the authorized message content. It also refetches on connection/reconnection, window focus and every five seconds while visible, including read status updates. Temporary refresh errors keep the current conversation and unsent draft. Drafts are kept in the open page; they are not saved across a full reload or navigation away.

Vite proxies `/threads`, the exact `/messages/list` and `/messages/send` paths, and `/ws`; conversation routes remain frontend pages. Development upstreams can be overridden through `USER_API`, `PROPERTY_API`, `BOOKING_API`, `MESSAGING_API` and `GATEWAY_API`. The browser uses a same-origin WebSocket (including `wss` under HTTPS); `VITE_WS_URL` can override that URL. A deployed reverse proxy needs equivalent REST and WebSocket routing. Do not proxy all `/messages/*` paths to the API.

The gateway addition covers messaging only; it does not complete booking/presence features in US-23. The responsive inbox also covers the layout specified by US-48.

## Verify

From the repository root:

```bash
python -m pytest services/messaging-service/tests -q
python -m pytest services/realtime-gateway/tests -q
python -m pytest tests/unit -q
ruff check .
```

Tests create uniquely named Mongo databases and remove only those databases afterward. The Kafka check publishes to `message.sent`, uses a unique consumer group and leaves existing topic data intact. Mongo defaults to port 27017 here; set `MONGO_URL` if your laptop uses another port. Unreachable infrastructure is reported as a skip locally; the existing CI service-test runner treats infrastructure skips as failures. Upstream lookup cases use controlled HTTP responses; the Mongo and Kafka checks use real services. Private logs and workflow notes are stored outside Git.

## Real browser verification

With user-service, property-service, messaging-service, the gateway, MongoDB, MySQL and Kafka running behind the frontend:

```bash
cd frontend
BASE_URL=http://127.0.0.1:5173 EVIDENCE_DIR=/absolute/private/output/folder npm run e2e:messaging
```

The local-only test creates generated demo accounts and a listing. It uses actual API-issued sessions in two Chrome browser contexts, tests bidirectional messaging, unauthorized access, lost-response retry, reconnect, persistence, history paging and desktop/mobile accessibility. It measures 50 message event timestamps against the moment their text appears in the receiver's DOM, saving raw samples and p50/p95/max in `latency.json`; p95 must be at most 2,000 ms. This measures a local development setup, not production capacity. `CHROME_PATH` can override the installed Chrome executable.

For a layout-only rerun after a completed fixture setup, add `LAYOUT_ONLY=1` and reuse the same `EVIDENCE_DIR`; its saved accounts must include both conversation IDs. This writes `layout-browser-results.json` without repeating the functional or latency checks. The normal run executes both sets of checks.

`EVIDENCE_DIR` must be outside the repository: it holds screenshots, results and a mode-600 `accounts.json` with generated demo credentials. Do not publish that file. No existing account, listing, Kafka topic or shared database is deleted by the browser test.
