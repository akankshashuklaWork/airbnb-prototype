"""Acceptance check for `make services-up`: the processes the script started really do the whole booking journey.

    guest -> POST :8003/bookings/request -> Kafka -> booking-worker PROCESS -> reservation PENDING in MySQL
          -> booking-relay PROCESS -> Kafka booking.pending

Nothing is started in-process here; this test only talks to what is already running, so it proves the script and not a
fixture. Skipped unless `make services-up` has been run. From the repo root:
    make up && make topics && make services-up
    .venv/bin/python -m pytest services/booking-service/tests/test_services_up.py -v -s
"""

from __future__ import annotations

import os
import time
import uuid
from datetime import date, timedelta
from pathlib import Path

import httpx
import jwt
import pytest
from test_e2e import db, event_for, wait_for

ROOT = Path(__file__).resolve().parents[3]
SECRET = os.environ.get("JWT_SECRET", "change-me-dev-only")  # the same default the script gives every service
HOST = f"host-up-{uuid.uuid4().hex[:8]}"
GUEST = f"guest-up-{uuid.uuid4().hex[:8]}"
PROPERTY_API, BOOKING_API = "http://127.0.0.1:8002", "http://127.0.0.1:8003"
PROCESSES = ["user-service", "property-service", "booking-service", "booking-worker", "booking-relay"]


def auth(sub: str, role: str) -> dict[str, str]:
    now = int(time.time())
    return {
        "Authorization": "Bearer " + jwt.encode({"sub": sub, "role": role, "iat": now, "exp": now + 900}, SECRET, "HS256")
    }


def alive(name: str) -> bool:
    pid_file = ROOT / ".run" / f"{name}.pid"
    if not pid_file.exists():
        return False
    try:
        os.kill(int(pid_file.read_text()), 0)
    except (OSError, ValueError):
        return False
    return True


@pytest.fixture(scope="module")
def running():
    down = [name for name in PROCESSES if not alive(name)]
    if down:
        pytest.skip(f"not running: {', '.join(down)}. Run `make services-up` first")


def test_the_started_processes_carry_a_booking_from_request_to_pending_to_kafka(running):
    created = httpx.post(
        f"{PROPERTY_API}/properties/create",
        headers=auth(HOST, "host"),
        timeout=5,
        json={
            "title": "services-up loft",
            "description": "Created by the services-up acceptance test.",
            "property_type": "LOFT",
            "address_line": "1 Main St",
            "city": "San Jose",
            "state": "CA",
            "capacity": 4,
            "bedrooms": 1,
            "bathrooms": 1.5,
            "nightly_price": 120,
            "cleaning_fee": 25,
        },
    )
    assert created.status_code == 201, created.text
    pid = created.json()["data"]["property_id"]
    start = date.today() + timedelta(days=90)
    try:
        asked = httpx.post(
            f"{BOOKING_API}/bookings/request",
            headers={**auth(GUEST, "guest"), "Idempotency-Key": f"up-{uuid.uuid4()}"},
            timeout=5,
            json={
                "property_id": pid,
                "check_in": start.isoformat(),
                "check_out": (start + timedelta(days=2)).isoformat(),
                "guest_count": 2,
            },
        )
        assert asked.status_code == 202, asked.text  # the API only accepted it: the worker has not run yet
        rid = asked.json()["data"]["reservation_id"]

        row = wait_for(
            lambda: next(iter(db("SELECT status FROM reservations WHERE reservation_id=%s", (rid,))), None),
            "the booking-worker process to save the reservation",
            60,
        )
        assert row["status"] == "PENDING"  # written by the separate worker process, after asking the real property-service
        env, key, partition, offset = wait_for(
            lambda: event_for("booking.pending", rid), "the booking-relay process to publish booking.pending", 60
        )
        assert env["payload"]["reservation_id"] == rid
        print(f"\nreservation {rid}: PENDING; booking.pending on Kafka partition={partition} offset={offset} key={key}")
    finally:
        db("DELETE FROM reservations WHERE guest_id = %s", (GUEST,))
        db("DELETE FROM outbox_events WHERE msg_key = %s", (pid,))
        db("DELETE FROM api_idempotency WHERE actor_id = %s", (GUEST,))
