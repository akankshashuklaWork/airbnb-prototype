# Realtime gateway — live messages, booking status and availability

This implements the WebSocket contract on port 8008 (api-specification 9.1): `message.new` (US-04), `booking.status` and `availability.changed` (US-23), and private `waitlist.offer` and `waitlist.expired` notifications (US-10). Presence (US-17) remains separate work.

From the repository root, install `requirements-dev.txt`, start Kafka and create the topics. Run:

```bash
cd services/realtime-gateway
export PYTHONPATH=../../shared/event-contracts/src:../../shared/platform/src:../../shared/api-contract/src
# JWT_SECRET must match user-service and messaging-service.
python -m uvicorn app.main:create_gateway_app --factory --port 8008 --no-access-log --log-level warning
```

Settings: `JWT_SECRET`, `KAFKA_BOOTSTRAP` (default `127.0.0.1:9092`), `ALLOWED_ORIGINS` (comma-separated; defaults to `http://localhost:5173,http://127.0.0.1:5173`). Keep origins restricted to the frontend's actual addresses. `/health` checks the process; `/ready` requires the Kafka consumer to have joined its group.

Connect to `/ws?token=<user-service JWT>`, then send `{"action":"subscribe","channel":"user:<your id>"}`. Subscriptions: the signed-in guest/host's own `user:<id>` channel, and any `property:<id>` channel (availability is public; at most 20 per connection). `unsubscribe` and `ping` are supported. Invalid or expired tokens close with 4401, unapproved browser origins with 4403, and an interrupted or overloaded connection with 1013. The token query is removed from the scope before the socket is accepted so server connection logs cannot print it.

Each gateway instance has its own `realtime-gw-<uuid>` consumer group, so all instances receive events for their locally connected users. The shared processor validates envelopes, suppresses duplicate notifications, and sends invalid events to `message.sent.dlq`; offsets are committed only after handling. The receiver gets IDs and the original event timestamp, never message text. The frontend reads content through the participant-protected messaging API.

Fan-out has no durable business writes. The instance retains the most recent 10,000 notification keys, and an older duplicate is harmless because the client refetches and merges by message ID. Clients refetch on connection/reconnection and periodically while visible. Kafka or socket failures therefore do not erase persisted conversations; slow clients reconnect and recover through REST. This is notification delivery with REST catch-up, not guaranteed socket replay.

## What it pushes, and how to add something

| Kafka topic | Frame | To |
|---|---|---|
| `message.sent` | `message.new` | the receiver's `user:<id>` |
| `booking.pending`, `.approved`, `.declined`, `.rejected`, `.cancelled` | `booking.status` (`status` = PENDING, CONFIRMED, DECLINED, REJECTED, CANCELLED) | the guest's and the host's `user:<id>` (a rejection: the guest only) |
| `availability.updated` | `availability.changed` | every subscriber of `property:<property_id>` |

Extend this service; do not start a second gateway on port 8008. To push something new, touch three places and agree the frame with the frontend first:

1. **Topic.** Add it to `TOPICS` in `app/consumer.py`. Every instance keeps its own `realtime-gw-<uuid>` group and starts from the latest offset, which is what a live push needs.
2. **Frame.** Add a branch to `Hub.publish` in `app/hub.py`: a frame type, the channel(s) it goes to, and a small `data` object. Keep the shared keys (`type`, `channel`, `event_type`, `trace_id`, `event_ts`, `server_ts`, `data`). Put identifiers, statuses and codes in `data`, never text a person typed.
3. **Channel.** A new kind of channel needs a rule in `change_subscription` in `app/main.py` (who may join it, and a limit).

Keep as is: the token and origin checks, closing the socket when the token expires, the scrubbed query string, the bounded per-connection queue (a slow client is dropped), and closing every socket when the Kafka consumer fails so clients reconnect and catch up over REST.

Tests: `tests/test_gateway.py` and `tests/test_live_booking.py` cover who receives what (fake hub); `tests/test_kafka_live.py` sends real events through a real broker and measures the delay (`.venv/bin/python -m pytest services/realtime-gateway/tests/test_kafka_live.py -v -s`).

```bash
# From the repository root; run service suites separately because each uses the Python package name app.
python -m pytest services/realtime-gateway/tests -q
```
