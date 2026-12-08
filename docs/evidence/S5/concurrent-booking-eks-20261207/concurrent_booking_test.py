"""Concurrent booking test against the AWS EKS deployment, through the PUBLIC URL (same path as a real user).

1. Create one host + one listing (city "Racetest") + N guests through the real APIs.
2. All N guests request the SAME nights at the same moment -> expect N x 202, N PENDING requests.
3. The host approves ALL N at the same moment -> expect exactly 1 CONFIRMED, the rest refused (409).
Prints a JSON report. Standard library only.   python3 concurrent_booking_test.py [N]
"""
import json
import sys
import time
import urllib.error
import urllib.request
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

BASE = "http://a3dddfeb9d97e410f9966c9282d766a4-1360890810.us-east-2.elb.amazonaws.com"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 10
RUN = uuid.uuid4().hex[:8]
PW = "RaceTest-" + RUN + "!"


def call(path, body, token=None, idem=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    if idem:
        headers["Idempotency-Key"] = idem
    req = urllib.request.Request(BASE + path, json.dumps(body).encode(), headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or b"{}"), r.headers.get("X-Trace-Id")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}"), e.headers.get("X-Trace-Id")


def data(resp):
    return resp[1].get("data", resp[1])


def login(email, role):
    s, body, _ = call("/auth/login", {"email": email, "password": PW, "role": role})
    assert s == 200, (s, body)
    return data((s, body))["token"]


def race(fn, items):
    with ThreadPoolExecutor(max_workers=len(items)) as pool:
        return list(pool.map(fn, items))


report = {"run": RUN, "base": BASE, "guests": N}

# 1. setup
host_email = f"race-host-{RUN}@example.test"
s, b, _ = call("/hosts/create", {"name": f"Race Host {RUN}", "email": host_email, "password": PW})
assert s == 201, (s, b)
host_tok = login(host_email, "host")
s, b, _ = call("/properties/create", {
    "title": f"Race test listing {RUN}", "description": "Concurrency test listing", "property_type": "APARTMENT",
    "address_line": "1 Test St", "city": "Racetest", "state": "CA", "capacity": 4, "bedrooms": 1, "bathrooms": 1,
    "nightly_price": 100}, host_tok)
assert s == 201, (s, b)
prop = data((s, b))["property_id"]
report["property_id"] = prop


def make_guest(i):
    email = f"race-guest-{RUN}-{i}@example.test"
    s, b, _ = call("/guests/create", {"first_name": "Race", "last_name": f"Guest{i}", "email": email, "password": PW})
    assert s == 201, (s, b)
    return login(email, "guest")


guests = race(make_guest, list(range(N)))
check_in = date.today() + timedelta(days=300)
dates = {"check_in": check_in.isoformat(), "check_out": (check_in + timedelta(days=3)).isoformat()}
report["dates"] = dates

# 2. N guests request the same nights at once
t0 = time.time()
reqs = race(lambda tok: call("/bookings/request", {"property_id": prop, **dates, "guest_count": 2}, tok, "race-" + uuid.uuid4().hex), guests)
report["request_statuses"] = dict(Counter(r[0] for r in reqs))
report["request_seconds"] = round(time.time() - t0, 2)
res_ids = [data(r)["reservation_id"] for r in reqs if r[0] == 202]

# wait for the workers to turn them into PENDING
for _ in range(30):
    s, b, _ = call("/bookings/byProperty", {"property_id": prop}, host_tok)
    items = data((s, b))
    items = items.get("items", items.get("reservations", items)) if isinstance(items, dict) else items
    statuses = Counter(x["status"] for x in items) if isinstance(items, list) else {}
    if sum(statuses.values()) >= len(res_ids):
        break
    time.sleep(1)
report["after_requests"] = dict(statuses)

# 3. host approves ALL of them at the same moment
t0 = time.time()
apps = race(lambda rid: call("/bookings/approve", {"reservation_id": rid}, host_tok, "approve-" + uuid.uuid4().hex), res_ids)
report["approve_seconds"] = round(time.time() - t0, 2)
report["approve_results"] = dict(Counter(f"{a[0]} {a[1].get('error', {}).get('code', '') if a[0] != 200 else 'OK'}".strip() for a in apps))
winner = [rid for rid, a in zip(res_ids, apps) if a[0] == 200]
report["winner"] = winner

time.sleep(2)
s, b, _ = call("/bookings/byProperty", {"property_id": prop}, host_tok)
items = data((s, b))
items = items.get("items", items.get("reservations", items)) if isinstance(items, dict) else items
report["final_statuses"] = dict(Counter(x["status"] for x in items))
report["passed"] = (report["request_statuses"] == {202: N} and len(winner) == 1
                    and report["final_statuses"].get("CONFIRMED") == 1)
print(json.dumps(report, indent=2))
sys.exit(0 if report["passed"] else 1)
