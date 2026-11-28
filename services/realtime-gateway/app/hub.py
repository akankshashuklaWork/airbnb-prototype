"""Own-user invalidations. Message bodies remain behind the messaging REST authorization check."""

import asyncio
from dataclasses import dataclass, field
from datetime import UTC, datetime


@dataclass(eq=False)
class Connection:
    user: str
    subscribed: bool = False
    queue: asyncio.Queue = field(default_factory=lambda: asyncio.Queue(maxsize=100))


class Hub:
    def __init__(self):
        self.connections: set[Connection] = set()
        self.ready = False

    def stop_connection(self, connection):
        while not connection.queue.empty():
            connection.queue.get_nowait()
        connection.queue.put_nowait(None)
        self.connections.discard(connection)

    async def unavailable(self):
        self.ready = False
        for connection in list(self.connections):
            self.stop_connection(connection)

    async def publish(self, event):
        payload = event["payload"]
        frame = {
            "type": "message.new",
            "channel": "user:" + payload["receiver_id"],
            "event_type": event["event_type"],
            "trace_id": event["trace_id"],
            "event_ts": event["timestamp"],
            "server_ts": datetime.now(UTC).isoformat(),
            "data": {
                key: payload.get(key) for key in ("message_id", "thread_id", "sender_id", "receiver_id", "property_id")
            },
        }
        for connection in list(self.connections):
            if connection.subscribed and connection.user == payload["receiver_id"]:
                try:
                    connection.queue.put_nowait(frame)
                except asyncio.QueueFull:
                    self.stop_connection(connection)
