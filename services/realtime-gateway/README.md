# Realtime gateway — live messages

This implements the `message.new` part of the shared WebSocket contract on port 8008. Booking, availability, waitlist and presence channels remain separate work for US-23/US-17.

From the repository root, install `requirements-dev.txt`, start Kafka and create the topics. Run:

```bash
cd services/realtime-gateway
export PYTHONPATH=../../shared/event-contracts/src:../../shared/platform/src:../../shared/api-contract/src
# JWT_SECRET must match user-service and messaging-service.
python -m uvicorn app.main:create_gateway_app --factory --port 8008 --no-access-log --log-level warning
```

Settings: `JWT_SECRET`, `KAFKA_BOOTSTRAP` (default `127.0.0.1:9092`), `ALLOWED_ORIGINS` (comma-separated; defaults to `http://localhost:5173,http://127.0.0.1:5173`). Keep origins restricted to the frontend's actual addresses. `/health` checks the process; `/ready` requires the Kafka consumer to have joined its group.

Connect to `/ws?token=<user-service JWT>`, then send `{"action":"subscribe","channel":"user:<your id>"}`. Only the signed-in guest/host's own channel is accepted. `unsubscribe` and `ping` are supported. Invalid or expired tokens close with 4401, unapproved browser origins with 4403, and an interrupted or overloaded connection with 1013. The token query is removed from the scope before the socket is accepted so server connection logs cannot print it.

Each gateway instance has its own `realtime-gw-<uuid>` consumer group, so all instances receive events for their locally connected users. The shared processor validates envelopes, suppresses duplicate notifications, and sends invalid events to `message.sent.dlq`; offsets are committed only after handling. The receiver gets IDs and the original event timestamp, never message text. The frontend reads content through the participant-protected messaging API.

Fan-out has no durable business writes. The instance retains the most recent 10,000 notification keys, and an older duplicate is harmless because the client refetches and merges by message ID. Clients refetch on connection/reconnection and periodically while visible. Kafka or socket failures therefore do not erase persisted conversations; slow clients reconnect and recover through REST. This is notification delivery with REST catch-up, not guaranteed socket replay.

```bash
# From the repository root; run service suites separately because each uses the Python package name app.
python -m pytest services/realtime-gateway/tests -q
```
