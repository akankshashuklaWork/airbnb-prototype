"""Seed realistic demo data through the real services: hosts, guests, listings, past stays with reviews, pending requests.

    make up && make topics && make services-up
    .venv/bin/python scripts/seed_demo_data.py --creds ~/demo-creds.json
    .venv/bin/python scripts/seed_demo_data.py --creds ~/demo-creds.json --retire-test-listings

Listings, accounts, reviews and booking requests go through the public APIs, so every event, outbox row and cache
invalidation happens as in real use, and ratings are computed by the property-rating-updater from real reviews.
Two steps write to MySQL directly, as scripts/seed_audit_data.py does:
  * past stays (the booking API refuses past dates) are inserted into booking_db so they can be reviewed;
  * --retire-test-listings marks listings left by test runs (cities "Oracle City ...", "Audit Town", and titles the
    test suites use, such as "E2E loft", "IT loft" or "racer 3"; see TEST_TITLES) as DELETED in property_db and bumps
    the search cache namespaces in Redis.

All demo accounts share one random password, written with the e-mail addresses to the --creds file (mode 600, must be
outside the repository). Run it again with DEMO_PASSWORD set to that password to finish a partial run: existing
accounts are reused and listings whose title the host already has are skipped.
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
import time
import unicodedata
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def url(name: str, port: int) -> str:
    return os.getenv(name, f"http://127.0.0.1:{port}")


USER, PROPERTY = url("USER_URL", 8001), url("PROPERTY_URL", 8002)
BOOKING, REVIEW = url("BOOKING_URL", 8003), url("REVIEW_URL", 8005)

CITIES = {
    "San Jose": ("CA", 37.3382, -121.8863),
    "San Francisco": ("CA", 37.7749, -122.4194),
    "Santa Cruz": ("CA", 36.9741, -122.0308),
    "Los Angeles": ("CA", 34.0522, -118.2437),
    "San Diego": ("CA", 32.7157, -117.1611),
    "South Lake Tahoe": ("CA", 38.9399, -119.9772),
}

HOSTS = [
    ("Maya Chen", "+14085550101"), ("Daniel Ortiz", "+14155550102"), ("Priya Natarajan", "+18315550103"),
    ("Samuel Brooks", "+12135550104"), ("Elena Rossi", "+16195550105"), ("Owen Fischer", "+15305550106"),
]
GUESTS = [
    ("Asha", "Rao", "San Jose, CA"), ("Lucas", "Martin", "Oakland, CA"), ("Hannah", "Kim", "Sacramento, CA"),
    ("Mateo", "Garcia", "Fresno, CA"), ("Grace", "Okafor", "Portland, OR"), ("Noah", "Patel", "Seattle, WA"),
    ("Chloe", "Dubois", "Austin, TX"), ("Ravi", "Iyer", "Denver, CO"),
]


@dataclass
class Listing:
    host: int
    city: str
    kind: str
    title: str
    street: str
    guests: int
    bedrooms: int
    bathrooms: float
    price: int
    cleaning: int
    amenities: list[str]
    about: str
    ratings: list[int] = field(default_factory=list)
    instant: bool = False


LISTINGS = [Listing(**row) for row in json.loads((ROOT / "scripts" / "demo_listings.json").read_text())]

REVIEW_TEXT = {
    5: ["Spotless and exactly as described. The host answered every question within minutes.",
        "One of the best stays we have had. Comfortable beds and a well equipped kitchen.",
        "Great location and very easy check-in. We would book it again."],
    4: ["Comfortable and clean. A little street noise at night, otherwise a lovely stay.",
        "Good value for the area. Parking was easy and the host was helpful.",
        "Nice place, slightly smaller than the photos suggest but well kept."],
    3: ["Fine for a short stay. The heating took a while to warm up.",
        "Location was convenient, but the room needed a better clean before we arrived."],
}
TEST_TITLES = ("IT loft", "Save me", "first", "services-up loft", "Sunny loft near downtown", "Loft",
               "New lakeside cabin", "ignored extra fields are fine", "A", "B", "x", "t")
HOST_REPLY ="Thank you for staying with us and for the kind words. You are welcome back any time."


def call(base: str, path: str, body: dict, token: str | None = None, key: str | None = None) -> tuple[int, dict]:
    headers = {"content-type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    if key:
        headers["Idempotency-Key"] = key
    request = urllib.request.Request(base + path, data=json.dumps(body).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read() or b"{}")


def must(result: tuple[int, dict], *allowed: int, label: str) -> dict:
    status, body = result
    if status not in allowed:
        sys.exit(f"{label}: HTTP {status} {json.dumps(body)[:400]}")
    return body.get("data", body)


def slug(name: str) -> str:
    return name.lower().replace(" ", "-")


def account(role: str, email: str, profile: dict, password: str) -> dict:
    status, body = call(USER, f"/{role}s/create", {**profile, "email": email, "password": password})
    if status not in (201, 409):
        sys.exit(f"create {email}: HTTP {status} {json.dumps(body)[:300]}")
    login = must(call(USER, "/auth/login", {"email": email, "password": password, "role": role}), 200,
                 label=f"login {email} (an existing account needs DEMO_PASSWORD set to its password)")
    return {"id": login["user"]["id"], "token": login["token"], "email": email}


def connect(database: str, user: str, password_env: str, default_password: str):
    import pymysql

    return pymysql.connect(host=os.getenv("MYSQL_HOST", "127.0.0.1"), port=int(os.getenv("MYSQL_PORT", "3307")),
                           user=user, password=os.getenv(password_env, default_password), database=database,
                           autocommit=True)


def retire_test_listings() -> None:
    conn = connect("property_db", "property_svc", "PROPERTY_DB_PASSWORD", "dev_property_pw")
    titles = ", ".join(["%s"] * len(TEST_TITLES))
    where = ("status <> 'DELETED' AND (city LIKE 'Oracle City%%' OR city = 'Audit Town' OR title LIKE 'E2E %%' "
             f"OR title LIKE 'Race house%%' OR title LIKE 'racer %%' OR TRIM(title) IN ({titles}))")
    with conn.cursor() as cur:
        cur.execute(f"SELECT DISTINCT city FROM properties WHERE {where}", TEST_TITLES)
        cities = [row[0] for row in cur.fetchall()]
        retired = cur.execute(
            f"UPDATE properties SET status = 'DELETED', row_version = row_version + 1 WHERE {where}", TEST_TITLES)
    print(f"retired {retired} test listings in {len(cities)} cities")
    try:
        import redis

        client = redis.Redis.from_url(os.getenv("REDIS_URL", "redis://127.0.0.1:6380/0"), socket_timeout=2)
        for city in [*cities, None]:
            plain = None if city is None else "".join(
                ch for ch in unicodedata.normalize("NFKD", city) if not unicodedata.combining(ch)).casefold()
            client.incr("search:ns:global" if plain is None else f"search:ns:city:{plain}")
        print("search cache namespaces bumped")
    except Exception as exc:
        print(f"search cache not bumped ({exc}); cached searches expire within 60 s")


def wait_until(check, seconds: float = 30.0, step: float = 0.5):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        found = check()
        if found:
            return found
        time.sleep(step)
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--creds", required=True, help="where to write the demo e-mails and password (outside the repo)")
    parser.add_argument("--retire-test-listings", action="store_true", help="soft-delete listings left by test runs")
    parser.add_argument("--domain", default="example.test", help="e-mail domain for the demo accounts")
    args = parser.parse_args()
    creds = Path(args.creds).expanduser().resolve()
    if ROOT in creds.parents:
        sys.exit("--creds must be outside the repository")

    if args.retire_test_listings:
        retire_test_listings()

    password = os.getenv("DEMO_PASSWORD") or "Demo-" + secrets.token_urlsafe(12)
    hosts = [account("host", f"demo-host-{slug(name)}@{args.domain}", {"name": name, "phone": phone}, password)
             for name, phone in HOSTS]
    guests = [account("guest", f"demo-guest-{slug(first)}@{args.domain}",
                      {"first_name": first, "last_name": last, "location": home}, password)
              for first, last, home in GUESTS]
    creds.parent.mkdir(parents=True, exist_ok=True)
    creds.write_text(json.dumps({"password": password, "hosts": [h["email"] for h in hosts],
                                 "guests": [g["email"] for g in guests]}, indent=2))
    creds.chmod(0o600)
    print(f"{len(hosts)} hosts and {len(guests)} guests ready; credentials in {creds}")

    created: list[tuple[Listing, str]] = []
    for index, item in enumerate(LISTINGS):
        host = hosts[item.host]
        mine = must(call(PROPERTY, "/properties/search", {"host_id": host["id"], "page_size": 50}, host["token"]), 200,
                    label="host listings")
        existing = next((p["property_id"] for p in mine if p["title"] == item.title), None)
        if existing:
            created.append((item, existing))
            continue
        state, lat, lng = CITIES[item.city]
        body = {
            "title": item.title, "description": item.about, "property_type": item.kind, "address_line": item.street,
            "city": item.city, "state": state, "latitude": round(lat + ((index * 37) % 11 - 5) * 0.004, 6),
            "longitude": round(lng + ((index * 53) % 11 - 5) * 0.004, 6), "capacity": item.guests,
            "bedrooms": item.bedrooms, "bathrooms": item.bathrooms, "nightly_price": item.price,
            "cleaning_fee": item.cleaning, "amenities": item.amenities, "instant_book": item.instant, "status": "ACTIVE",
        }
        created.append((item, must(call(PROPERTY, "/properties/create", body, host["token"]), 201,
                                   label=f"create {item.title}")["property_id"]))
    print(f"{len(created)} listings ready")

    booking = connect("booking_db", "booking_svc", "BOOKING_DB_PASSWORD", "dev_booking_pw")
    run = uuid.uuid4().hex[:8]
    reviews = 0
    for index, (item, property_id) in enumerate(created):
        host = hosts[item.host]
        with booking.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM reservations WHERE property_id = %s AND idempotency_key LIKE 'demo-past-%%'",
                        (property_id,))
            if cur.fetchone()[0]:
                continue
        for k, rating in enumerate(item.ratings):
            guest = guests[(index + k) % len(guests)]
            check_in = date.today() - timedelta(days=14 + 9 * k + index % 5)
            nights = 2 + (index + k) % 3
            subtotal = item.price * nights
            breakdown = {"nights": nights, "nightly_price": float(item.price), "subtotal": float(subtotal),
                         "cleaning_fee": float(item.cleaning), "service_fee": round(subtotal * 0.1, 2),
                         "total": round(subtotal * 1.1 + item.cleaning, 2), "currency": "USD"}
            reservation_id = "reservation-" + str(uuid.uuid4())
            with booking.cursor() as cur:
                cur.execute(
                    "INSERT INTO reservations (reservation_id, property_id, guest_id, host_id, check_in, check_out, "
                    "guest_count, price_breakdown, status, idempotency_key, trace_id) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'CONFIRMED', %s, %s)",
                    (reservation_id, property_id, guest["id"], host["id"], check_in, check_in + timedelta(days=nights),
                     min(2, item.guests), json.dumps(breakdown), f"demo-past-{run}-{index}-{k}",
                     f"trace-demo-{run}-{index}-{k}"),
                )
            texts = REVIEW_TEXT[rating if rating in REVIEW_TEXT else 5]
            review = must(call(REVIEW, "/reviews/create", {
                "reservation_id": reservation_id, "rating": rating, "review_text": texts[(index + k) % len(texts)],
                "categories": {"cleanliness": rating, "communication": min(5, rating + 1 if rating < 5 else 5)},
            }, guest["token"]), 201, label=f"review {item.title}")
            reviews += 1
            if rating >= 4 and k % 2 == 0:
                must(call(REVIEW, "/reviews/respond", {"review_id": review["review_id"], "response_text": HOST_REPLY},
                          host["token"]), 200, label="host reply")
    print(f"{reviews} reviews written")

    pending = 0
    for n, (item, property_id) in enumerate([pair for pair in created if not pair[0].instant][:4]):
        guest = guests[-1 - n]
        start = date.today() + timedelta(days=21 + 7 * n)
        status, body = call(BOOKING, "/bookings/request", {
            "property_id": property_id, "check_in": str(start), "check_out": str(start + timedelta(days=3)),
            "guest_count": min(2, item.guests), "guest_message": "Hi, we would love to stay for a long weekend.",
        }, guest["token"], key=f"demo-request-{property_id}-{start}")
        if status == 202:
            pending += 1
    print(f"{pending} booking requests sent")

    def rated() -> int | None:
        count = 0
        for item, property_id in created:
            data = must(call(PROPERTY, "/properties/get", {"property_id": property_id}), 200, label="get listing")
            count += int(data.get("review_count") or 0) >= len(item.ratings) > 0
        return count if count == sum(1 for item, _ in created if item.ratings) else None

    done = wait_until(rated, seconds=60)
    total = sum(1 for item, _ in created if item.ratings)
    print(f"ratings applied: {done if done is not None else 'not all'} of {total} listings"
          + ("" if done is not None else " (is property-rating-updater running?)"))


if __name__ == "__main__":
    main()
