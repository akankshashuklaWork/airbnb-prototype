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

## Extending it for another feature (for example live booking status, US-23)

Extend this service; do not start a second gateway on port 8008. Today everything in it is specific to messages, so adding a feature means touching four places. Agree the frame format with the owners of US-23 and US-17 first, because the frontend parses it.

1. **Topics.** `consume()` in `app/consumer.py` subscribes to `["message.sent"]` and its `handle` passes each validated event to `hub.publish`. Add the new topics to that list. Every instance keeps its own `realtime-gw-<uuid>` group and starts from the latest offset, which is what a live push needs.
2. **Frames.** `Hub.publish` in `app/hub.py` builds one `message.new` frame from `payload["receiver_id"]` and sends it to that user's connections. Give each new event type its own frame type and its own recipient rule, and keep the shared keys (`type`, `channel`, `event_type`, `trace_id`, `event_ts`, `server_ts`, `data`) so the client has one parser. Put identifiers in `data`, never message text or personal data; the client reads content through the protected REST API.
3. **Channels.** In `app/main.py` the `receive()` loop accepts `subscribe` and `unsubscribe` only for `user:<your own id>`, and a connection has one `subscribed` flag. A new channel kind (for example `property:<id>`) needs its own authorization rule there, and the flag becomes a set of channels.
4. **Keep as is.** The token and origin checks, closing the socket when the token expires, the scrubbed query string, the bounded per-connection queue (a slow client is dropped), and the rule that a failed Kafka consumer closes all sockets so clients reconnect and catch up.

Test it the way `tests/test_gateway.py` does: authorization of the channel, delivery to the right user only, and nothing delivered to anyone else.

```bash
# From the repository root; run service suites separately because each uses the Python package name app.
python -m pytest services/realtime-gateway/tests -q
```
