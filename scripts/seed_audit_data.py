"""Seed real data through the REAL local services for frontend/e2e/real-stack-audit.e2e.mjs (US-46 dashboard, US-48 inbox).

    make up && make topics && make services-up
    .venv/bin/python scripts/seed_audit_data.py /tmp/audit/creds.json

It creates a host and a guest, four listings, an upcoming approved stay, a pending request, a saved listing, two
conversations (one with a host reply the guest has read), a review with a host reply and one recommendation request.
One row is written straight into booking_db: a confirmed stay in the past, because the booking API rejects past dates.

Local development only. The accounts, listings and reservations stay in the dev databases afterwards. The creds file
holds fresh bearer tokens for the two accounts and is written with mode 600; keep it out of git.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import date, timedelta

import pymysql

USER, PROPERTY, BOOKING, MESSAGING, REVIEW, AI = (
    f"http://127.0.0.1:{port}" for port in (8001, 8002, 8003, 8004, 8005, 8007)
)
CREDS_PATH = sys.argv[1] if len(sys.argv) > 1 else "/tmp/audit/creds.json"
RUN = str(int(time.time()))
PASSWORD = f"Audit-{uuid.uuid4()}"


def call(base: str, path: str, body: dict | None = None, token: str | None = None, key: str | None = None):
    headers = {"content-type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    if key:
        headers["Idempotency-Key"] = key
    request = urllib.request.Request(base + path, data=json.dumps(body or {}).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read() or b"{}")


def must(result, *allowed: int, label: str):
    status, body = result
    assert status in allowed, (label, status, body)
    return body.get("data", body)


def account(role: str, profile: dict):
    email = f"audit-{role}-{RUN}@example.test"
    must(call(USER, f"/{role}s/create", {**profile, "email": email, "password": PASSWORD}), 201, label=f"create {role}")
    login = must(call(USER, "/auth/login", {"email": email, "password": PASSWORD, "role": role}), 200, label=f"login {role}")
    return {"id": login["user"]["id"], "token": login["token"], "email": email}


def main() -> None:
    host = account("host", {"name": f"Audit Host {RUN}"})
    guest = account("guest", {"first_name": "Audit", "last_name": "Guest"})

    def listing(title: str, price: int):
        body = {
            "title": title, "description": "Created by scripts/seed_audit_data.py", "property_type": "APARTMENT",
            "address_line": "1 Audit St", "city": "Audit Town", "state": "CA", "capacity": 4, "bedrooms": 2,
            "bathrooms": 1, "nightly_price": price, "cleaning_fee": 25, "status": "ACTIVE", "amenities": ["wifi", "kitchen"],
        }
        return must(call(PROPERTY, "/properties/create", body, host["token"]), 201, label="listing")["property_id"]

    past = listing("Audit lakeside cabin (past stay)", 120)
    upcoming = listing("Audit city loft (upcoming stay)", 150)
    pending = listing("Audit garden studio (pending request)", 90)
    long_title = "Audit hillside house with a very long title that should wrap on a phone without breaking the layout"
    saved = listing(long_title, 210)

    # The booking API takes no past dates, so the past stay is inserted directly (booking_db, local only).
    past_reservation = "reservation-" + str(uuid.uuid4())
    check_in = date.today() - timedelta(days=30)
    breakdown = {"total": 421.0, "nights": 3, "currency": "USD", "subtotal": 360.0, "service_fee": 36.0,
                 "cleaning_fee": 25.0, "nightly_price": 120.0}
    connection = pymysql.connect(host="127.0.0.1", port=int(os.getenv("MYSQL_PORT", "3307")), user="booking_svc",
                                 password=os.getenv("BOOKING_DB_PASSWORD", "dev_booking_pw"), database="booking_db",
                                 autocommit=True)
    connection.cursor().execute(
        "INSERT INTO reservations (reservation_id, property_id, guest_id, host_id, check_in, check_out, guest_count, "
        "price_breakdown, status, idempotency_key, trace_id) VALUES (%s, %s, %s, %s, %s, %s, 2, %s, 'CONFIRMED', %s, %s)",
        (past_reservation, past, guest["id"], host["id"], check_in, check_in + timedelta(days=3), json.dumps(breakdown),
         "audit-past-" + RUN, "trace-audit-" + RUN),
    )

    def request(property_id: str, days_ahead: int, nights: int, label: str) -> str:
        start = date.today() + timedelta(days=days_ahead)
        body = {"property_id": property_id, "check_in": str(start), "check_out": str(start + timedelta(days=nights)),
                "guest_count": 2, "guest_message": "Audit request"}
        return must(call(BOOKING, "/bookings/request", body, guest["token"], key=f"audit-{label}-{RUN}"), 202,
                    label=label)["reservation_id"]

    approved = request(upcoming, 200, 3, "upcoming")
    waiting = request(pending, 220, 2, "pending")
    time.sleep(3)  # the booking worker creates the reservations asynchronously
    must(call(BOOKING, "/bookings/approve", {"reservation_id": approved}, host["token"], key=f"audit-approve-{RUN}"), 200,
         label="approve")
    must(call(PROPERTY, "/properties/save", {"property_id": saved, "action": "save"}, guest["token"]), 200, label="save")

    def send(thread_id: str, who: dict, text: str, key: str) -> None:
        body = {"thread_id": thread_id, "message_text": text, "client_message_id": f"{key}-{RUN}"}
        must(call(MESSAGING, "/messages/send", body, who["token"]), 201, label=key)

    def thread(property_id: str) -> str:
        body = {"participant_id": host["id"], "property_id": property_id}
        return must(call(MESSAGING, "/threads/open", body, guest["token"]), 200, 201, label="thread")["thread_id"]

    first, second = thread(upcoming), thread(past)
    send(first, guest, "Hi! Is early check-in possible for our stay?", "g1")
    send(first, host, "Hello, yes from 1 pm. " + "The keys are in the lockbox by the side door. " * 4, "h1")
    call(MESSAGING, "/messages/list", {"thread_id": first}, guest["token"])  # the guest reads the host's reply
    send(first, guest, "Great, thank you!", "g2")
    send(second, guest, "Thanks for hosting us last month.", "g3")
    review = must(call(REVIEW, "/reviews/create", {"reservation_id": past_reservation, "rating": 5, "review_text":
                  "A peaceful stay by the lake. Spotless, quiet and exactly as described."}, guest["token"]), 201,
                  label="review")
    must(call(REVIEW, "/reviews/respond", {"review_id": review["review_id"], "response_text":
                  "Thank you, you are welcome back any time."}, host["token"]), 200, 201, label="reply")
    window = (date.today() + timedelta(days=100), date.today() + timedelta(days=103))
    status, task = call(AI, "/ai/requests", {"request_text": f"Two guests in Audit Town from {window[0]} to {window[1]}, "
                        "budget 200 dollars a night, wifi and kitchen"}, guest["token"], key=f"audit-ai-{RUN}")

    creds = {"run": RUN, "host": host, "guest": guest, "threads": [first, second],
             "reservations": {"past": past_reservation, "upcoming": approved, "pending": waiting},
             "ai_task": (task.get("data") or {}).get("task_id") if status == 202 else None,
             "properties": [past, upcoming, pending, saved]}
    os.makedirs(os.path.dirname(CREDS_PATH) or ".", exist_ok=True)
    with open(CREDS_PATH, "w") as out:
        json.dump(creds, out)
    os.chmod(CREDS_PATH, 0o600)
    print(f"seeded run {RUN}: creds in {CREDS_PATH} (mode 600)")


if __name__ == "__main__":
    main()
