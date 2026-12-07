"""Create one house and two cheaper non-house listings in a city of their own, through the real property API."""
import json, secrets, sys, time, urllib.request, urllib.error
USER, PROPERTY = "http://user-service:8001", "http://property-service:8002"
RUN = str(int(time.time())); PW = "Rf-" + secrets.token_hex(8)
CITY = "Reflectville " + "".join(chr(65 + int(d)) for d in RUN[-5:])
def call(base, path, body, token=None):
    h = {"content-type": "application/json", "Idempotency-Key": "rf-" + secrets.token_hex(6)}
    if token: h["Authorization"] = "Bearer " + token
    r = urllib.request.Request(base + path, json.dumps(body).encode(), h, method="POST")
    try:
        with urllib.request.urlopen(r, timeout=20) as x: return x.status, json.loads(x.read())
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"{}")
s, _ = call(USER, "/hosts/create", {"name": f"Reflect Host {RUN}", "email": f"reflect.{RUN}@example.test", "password": PW}); assert s == 201, s
s, d = call(USER, "/auth/login", {"email": f"reflect.{RUN}@example.test", "password": PW, "role": "host"}); token = d["data"]["token"]
made = {}
for title, ptype, price in (("Cozy condo", "CONDO", 90), ("Bright apartment", "APARTMENT", 95), ("Family house", "HOUSE", 180)):
    s, d = call(PROPERTY, "/properties/create", {"title": f"{title} in {CITY}", "description": "Listing for the reflection check.",
        "property_type": ptype, "address_line": "1 Reflection Road", "city": CITY, "state": "CA", "capacity": 4, "bedrooms": 2,
        "bathrooms": 1, "nightly_price": price, "cleaning_fee": 20, "amenities": ["wifi", "kitchen"], "status": "ACTIVE"}, token)
    assert s == 201, (s, d); made[d["data"]["property_id"]] = ptype
print(json.dumps({"city": CITY, "listings": made}))
