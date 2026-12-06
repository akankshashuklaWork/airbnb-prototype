"""Drive a host's history through the real services, then ask the risk agent about it (US-27, brief 7.1).

Run from the repository root with the stack up and the ai-features worker running, against the benchmark databases:

    MYSQL_PORT=3317 MONGO_DB=rental_benchmark python docs/evidence/S13/real-risk-features-20261206/scenario.py

Host A: 8 booking requests; 5 approved, 1 declined, 2 left pending (under 24 hours old); 2 of the confirmed stays then
cancelled by the host; 6 past stays reviewed by guests, 2 of them complaining about cleanliness.
Host B: a similar listing in the same city with no history at all.
"""
import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import date, timedelta

import pymysql
from pymongo import MongoClient

USER, PROPERTY, BOOKING, REVIEW, AI = (f"http://127.0.0.1:{p}" for p in (8001, 8002, 8003, 8005, 8007))
RUN = str(int(time.time()))
PASSWORD = "Scn-" + secrets.token_hex(8)
CITY = "Featureville " + "".join(chr(65 + int(d)) for d in RUN[-5:])   # letters only: the parser skips a city with digits


def call(base, path, body, token=None, key=None, method="POST"):
    headers = {"content-type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    if key or method == "POST":
        headers["Idempotency-Key"] = key or f"scn-{uuid.uuid4()}"
    data = json.dumps(body).encode() if method == "POST" else None
    request = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read() or b"{}")


def must(result, *allowed, label):
    status, body = result
    if status not in allowed:
        sys.exit(f"{label}: HTTP {status} {json.dumps(body)[:300]}")
    return body.get("data", body)


def account(role, name):
    profile = {"name": f"{name} {RUN}"} if role == "host" else {"first_name": name, "last_name": f"S{RUN[-5:]}"}
    email = f"{name.lower()}.{RUN}@example.test"
    must(call(USER, f"/{role}s/create", {**profile, "email": email, "password": PASSWORD}), 201, label=f"create {name}")
    login = must(call(USER, "/auth/login", {"email": email, "password": PASSWORD, "role": role}), 200, label="login")
    return {"id": login["user"]["id"], "token": login["token"]}


def listing(host, title, price):
    return must(call(PROPERTY, "/properties/create", {
        "title": title, "description": "Scenario listing for the risk signals.", "property_type": "APARTMENT",
        "address_line": "1 Scenario Street", "city": CITY, "state": "CA", "capacity": 4, "bedrooms": 1, "bathrooms": 1,
        "nightly_price": price, "cleaning_fee": 20, "amenities": ["wifi", "kitchen"], "status": "ACTIVE",
    }, host["token"]), 201, label=title)["property_id"]


def wait(check, seconds=40.0):
    end = time.time() + seconds
    while time.time() < end:
        value = check()
        if value:
            return value
        time.sleep(0.5)
    sys.exit("timed out waiting for the services")


host_a, host_b = account("host", "HostA"), account("host", "HostB")
guests = [account("guest", f"Guest{i}") for i in range(8)]
prop_a, prop_b = listing(host_a, f"Hosted by A in {CITY}", 120), listing(host_b, f"Hosted by B in {CITY}", 125)
print("listings", prop_a, prop_b)

reservations = []
for i, guest in enumerate(guests):
    start = date.today() + timedelta(days=60 + 7 * i)
    body = {"property_id": prop_a, "check_in": str(start), "check_out": str(start + timedelta(days=2)), "guest_count": 2}
    reservations.append(must(call(BOOKING, "/bookings/request", body, guest["token"]), 202, label="request")["reservation_id"])
for rid, guest in zip(reservations, guests, strict=True):
    wait(lambda rid=rid, guest=guest: call(BOOKING, "/bookings/get", {"reservation_id": rid}, guest["token"])[0] == 200)
for rid in reservations[:5]:
    must(call(BOOKING, "/bookings/approve", {"reservation_id": rid}, host_a["token"]), 200, label="approve")
must(call(BOOKING, "/bookings/decline", {"reservation_id": reservations[5], "reason": "Not available"}, host_a["token"]),
     200, label="decline")
for rid in reservations[:2]:
    must(call(BOOKING, "/bookings/cancel", {"reservation_id": rid, "reason": "Host had a plumbing problem"},
              host_a["token"]), 200, label="host cancels")

booking = pymysql.connect(host="127.0.0.1", port=int(os.getenv("MYSQL_PORT", "3307")), user="booking_svc",
                          password=os.getenv("BOOKING_DB_PASSWORD", "dev_booking_pw"), database="booking_db", autocommit=True)
reviews = [("The place was dirty and there were stains on the sheets.", 1), ("Not clean at all, smelly bathroom.", 2),
           ("Lovely stay, spotless.", 5), ("Great host and very clean.", 5), ("Comfortable and quiet.", 4),
           ("Would stay again.", 5)]
for k, (text, cleanliness) in enumerate(reviews):
    guest = guests[k]
    reservation_id = "reservation-" + str(uuid.uuid4())
    check_in = date.today() - timedelta(days=20 + 5 * k)
    with booking.cursor() as cur:
        cur.execute(
            "INSERT INTO reservations (reservation_id, property_id, guest_id, host_id, check_in, check_out, guest_count, "
            "price_breakdown, status, idempotency_key, trace_id) VALUES (%s,%s,%s,%s,%s,%s,2,%s,'CONFIRMED',%s,%s)",
            (reservation_id, prop_a, guest["id"], host_a["id"], check_in, check_in + timedelta(days=2),
             json.dumps({"nights": 2, "total": 260.0}), f"scn-past-{RUN}-{k}", f"trace-scn-{RUN}-{k}"))
    must(call(REVIEW, "/reviews/create", {"reservation_id": reservation_id, "rating": min(5, cleanliness + 1),
                                          "review_text": text, "categories": {"cleanliness": cleanliness}},
              guest["token"]), 201, label="review")

mongo = MongoClient(os.getenv("MONGO_URL", "mongodb://127.0.0.1:27017"))[os.getenv("MONGO_DB", "rental_mongo")]


def settled():
    doc = mongo["property_features"].find_one({"property_id": prop_a}, {"_id": 0})
    ok = doc and doc.get("host_stay_count") == 5 and doc.get("cleanliness_review_count") == 6 \
        and doc.get("response_sample_count") == 6 and doc.get("host_cancel_rate") == 0.4
    return doc if ok else None


features = wait(settled, 60.0)
print("features of the host's listing:", json.dumps(features, default=str))

start = date.today() + timedelta(days=200)
text = f"A stay in {CITY} for 2 guests from {start:%b} {start.day}, {start.year} to {start:%b} {start.day + 2}, " \
       f"{start.year} under $200 per night with wifi and a kitchen"
final = None
guest = guests[7]
task_id = must(call(AI, "/ai/requests", {"request_text": text}, guest["token"]), 202, label="ai request")["task_id"]
wait(lambda: call(AI, f"/ai/results/{task_id}", {}, guest["token"], method="GET")[0] == 200, 90.0)
final = must(call(AI, f"/ai/results/{task_id}", {}, guest["token"], method="GET"), 200, label="result")
opinion = mongo["debate_messages"].find_one({"task_id": task_id, "event_type": "debate.round.0.opinion",
                                             "payload.agent": "risk"}, {"_id": 0, "payload": 1})["payload"]
out = {"city": CITY, "task_id": task_id, "properties": {"host_a_with_history": prop_a, "host_b_no_history": prop_b},
       "features_of_host_a_listing": features, "risk_opinion": opinion, "recommended": final["final"].get("recommended_property_id"),
       "risks": final["final"].get("risks")}
print(json.dumps(out, indent=2, default=str))
