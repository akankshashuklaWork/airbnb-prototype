"""Who gets which push. Frames carry ids and statuses only; content stays behind the owning service's REST authorization.

    message.sent          -> `message.new`          to the receiver's `user:<id>` channel
    booking.*             -> `booking.status`       to the guest's and the host's `user:<id>` channels (US-23)
    availability.updated  -> `availability.changed` to every subscriber of `property:<id>` (US-23)

Every frame keeps the originating event's timestamp (`event_ts`) next to the gateway's own (`server_ts`), so end-to-end
latency can be measured (api-specification 9.1, R-13.4).
"""

import asyncio
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import uuid4

# The status a booking event means for the people involved (the values `/bookings/get` returns).
BOOKING_STATUS = {
    "booking.pending": "PENDING",
    "booking.approved": "CONFIRMED",
    "booking.declined": "DECLINED",
    "booking.rejected": "REJECTED",
    "booking.cancelled": "CANCELLED",
}


@dataclass(eq=False)
class Connection:
    user: str
    channels: set[str] = field(default_factory=set)
    queue: asyncio.Queue = field(default_factory=lambda: asyncio.Queue(maxsize=100))
    id: str = field(default_factory=lambda: uuid4().hex)
    property_id: str | None = None
    presence_joined: bool = False
    presence_unavailable: set[str] = field(default_factory=set)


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

    def enqueue(self, connection, frame):
        try:
            connection.queue.put_nowait(frame)
        except asyncio.QueueFull:
            self.stop_connection(connection)

    async def publish(self, event):
        kind, payload = event["event_type"], event["payload"]
        if kind == "message.sent":
            channel = "user:" + payload["receiver_id"]
            data = {key: payload.get(key) for key in ("message_id", "thread_id", "sender_id", "receiver_id", "property_id")}
            self._deliver(channel, self._frame("message.new", channel, event, data))
        elif kind in BOOKING_STATUS:
            data = {
                "reservation_id": payload["reservation_id"],
                "property_id": payload["property_id"],
                "status": BOOKING_STATUS[kind],
            }
            if payload.get("reason_code"):
                data["reason_code"] = payload["reason_code"]  # a code, never the free-text reason
            # booking.rejected has no host: the host never saw the request.
            people = (payload.get("guest_id"), payload.get("host_id"))
            for user in dict.fromkeys(person for person in people if person):
                self._deliver("user:" + user, self._frame("booking.status", "user:" + user, event, data))
        elif kind == "availability.updated":
            channel = "property:" + payload["property_id"]
            data = {key: payload.get(key) for key in ("start_date", "end_date", "action", "availability_version")}
            # no reservation id in it: a property channel is open to every signed-in user
            self._deliver(channel, self._frame("availability.changed", channel, event, data))
        elif kind == "waitlist.offered":
            channel = "user:" + payload["guest_id"]
            data = {
                key: payload.get(key)
                for key in ("waitlist_id", "property_id", "check_in", "check_out", "offer_expires_at")
            }
            self._deliver(channel, self._frame("waitlist.offer", channel, event, data))
        elif kind == "waitlist.expired":
            channel = "user:" + payload["guest_id"]
            data = {key: payload.get(key) for key in ("waitlist_id", "property_id", "reason")}
            self._deliver(channel, self._frame("waitlist.expired", channel, event, data))

    @staticmethod
    def _frame(frame_type, channel, event, data):
        return {
            "type": frame_type,
            "channel": channel,
            "event_type": event["event_type"],
            "trace_id": event["trace_id"],
            "event_ts": event["timestamp"],
            "server_ts": datetime.now(UTC).isoformat(),
            "data": data,
        }

    def _deliver(self, channel, frame):
        for connection in list(self.connections):
            if channel in connection.channels:
                self.enqueue(connection, frame)
