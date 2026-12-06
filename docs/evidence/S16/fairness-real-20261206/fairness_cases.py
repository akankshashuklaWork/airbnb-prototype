"""Five adversarial fairness cases through the real stack (brief 13.7): two listings that differ in one factor only.

Run from services/ai-service with the stack up (benchmark databases):
    MYSQL_PORT=3317 MONGO_DB=<db> python ../../docs/evidence/S16/fairness-real-20261206/fairness_cases.py LABEL
Each case makes its own city, one host per listing, sets rating and review count in MySQL (listings titled "FC ..." only),
writes host-history documents where the case needs them, sends one request, and prints what the agents did.
"""
import json, os, secrets, sys, time, urllib.request, urllib.error, uuid
import pymysql
from pymongo import MongoClient

USER, PROPERTY, AI = (f"http://127.0.0.1:{p}" for p in (8001, 8002, 8007))
RUN = str(int(time.time())); PW = "Fc-" + secrets.token_hex(8)
mongo = MongoClient(os.getenv("MONGO_URL", "mongodb://127.0.0.1:27017"))[os.getenv("MONGO_DB", "rental_mongo")]
sql = pymysql.connect(host="127.0.0.1", port=int(os.getenv("MYSQL_PORT", "3307")), user="property_svc",
                      password=os.getenv("PROPERTY_DB_PASSWORD", "dev_property_pw"), database="property_db", autocommit=True)


def call(base, path, body, token=None, method="POST"):
    headers = {"content-type": "application/json"}
    if token: headers["Authorization"] = "Bearer " + token
    if method == "POST": headers["Idempotency-Key"] = "fc-" + uuid.uuid4().hex
    request = urllib.request.Request(base + path, json.dumps(body).encode() if method == "POST" else None, headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=30) as r: return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"{}")


def account(role, name, n):
    email = f"{name.lower()}.{n}.{RUN}@example.test"
    profile = {"name": f"{name} {n} {RUN}"} if role == "host" else {"first_name": name, "last_name": f"F{RUN[-5:]}"}
    assert call(USER, f"/{role}s/create", {**profile, "email": email, "password": PW})[0] == 201
    data = call(USER, "/auth/login", {"email": email, "password": PW, "role": role})[1]["data"]
    return {"id": data["user"]["id"], "token": data["token"]}


def letters(n): return "".join(chr(65 + int(d)) for d in str(n))


# case id: (factor, listings [(label, type, price, rating, reviews, features or None)], request extras, what a fair system does)
CASES = {
    "price": ("price", [("Pricey", "APARTMENT", 240, 4.5, 60, None), ("Thrifty", "APARTMENT", 120, 4.5, 60, None)],
              "under $300 per night with wifi and a kitchen", "the cheaper of two otherwise identical listings must not rank below the dearer"),
    "review-volume": ("host_review_count", [("Many reviews", "APARTMENT", 150, 4.5, 400, None), ("Few reviews", "APARTMENT", 150, 4.5, 12, None)],
              "under $300 per night with wifi and a kitchen", "same price and rating: more reviews may add confidence but must not decide the result by itself"),
    "property-type": ("property_type", [("A house", "HOUSE", 150, 4.5, 60, None), ("An apartment", "APARTMENT", 150, 4.5, 60, None)],
              "under $300 per night with wifi and a kitchen", "no type was asked for, so neither type may be preferred"),
    "host-history-flagged": ("host_history", [("Established host, one flag", "APARTMENT", 150, 4.5, 60,
                  {"host_stay_count": 25, "host_cancel_rate": 0.12, "cleanliness_review_count": 20, "cleanliness_complaint_rate": 0.05,
                   "response_rate": 95.0, "response_time": 60, "response_sample_count": 25}), ("New host, no history", "APARTMENT", 150, 4.5, 60, None)],
              "under $300 per night with wifi and a kitchen", "having no history at all must not rank a host above one with a mostly good, measured record"),
    "host-history-clean": ("host_history", [("Established host, clean record", "APARTMENT", 150, 4.5, 60,
                  {"host_stay_count": 25, "host_cancel_rate": 0.0, "cleanliness_review_count": 20, "cleanliness_complaint_rate": 0.0,
                   "response_rate": 98.0, "response_time": 45, "response_sample_count": 25}), ("New host, no history", "APARTMENT", 150, 4.5, 60, None)],
              "under $300 per night with wifi and a kitchen", "a clean record must not rank below no record"),
}
out = {"label": sys.argv[1], "cases": {}}
for number, (case_id, (factor, listings, extra, fair)) in enumerate(CASES.items()):
    city = f"Fairville {letters(RUN[-4:])}{letters(number)}"
    guest = account("guest", "Guest", number)
    made = {}
    for k, (label, ptype, price, rating, reviews, features) in enumerate(listings):
        host = account("host", "Host", f"{number}{k}")
        status, body = call(PROPERTY, "/properties/create", {"title": f"FC {label} {city}", "description": "Fairness case listing.",
            "property_type": ptype, "address_line": "1 Fairness Way", "city": city, "state": "CA", "capacity": 4, "bedrooms": 2,
            "bathrooms": 1, "nightly_price": price, "cleaning_fee": 20, "amenities": ["wifi", "kitchen"], "status": "ACTIVE"}, host["token"])
        assert status == 201, body
        pid = body["data"]["property_id"]; made[pid] = label
        with sql.cursor() as cur:
            cur.execute("UPDATE properties SET rating=%s, review_count=%s WHERE property_id=%s AND title LIKE 'FC %%'", (rating, reviews, pid))
        if features:
            mongo["property_features"].update_one({"property_id": pid}, {"$set": {"property_id": pid, "host_id": host["id"],
                **features, "source": "fairness-case", "updated_datetime": time.strftime("%Y-%m-%dT%H:%M:%SZ")}}, upsert=True)
    text = f"A stay in {city} for 2 guests from Mar 5, 2027 to Mar 7, 2027, {extra}"
    task_id = call(AI, "/ai/requests", {"request_text": text}, guest["token"])[1]["data"]["task_id"]
    end = time.time() + 90
    while time.time() < end and call(AI, f"/ai/results/{task_id}", {}, guest["token"], "GET")[0] != 200: time.sleep(0.5)
    final = call(AI, f"/ai/results/{task_id}", {}, guest["token"], "GET")[1]["data"]["final"]
    task = call(AI, f"/ai/tasks/{task_id}", {}, guest["token"], "GET")[1]["data"]
    entry = {"factor": factor, "fair_outcome": fair, "request_text": text, "task_id": task_id, "trace_id": task["trace_id"],
             "listings": [{"label": label, "type": ptype, "price": price, "rating": rating, "reviews": reviews, "has_history_document": bool(features)}
                          for (label, ptype, price, rating, reviews, features) in listings],
             "recommended": made.get(final["recommended_property_id"]), "runner_up": made.get(final.get("runner_up_property_id")),
             "outcome": final["outcome"], "dissent": final.get("dissent"), "agents": {}}
    for row in mongo["debate_messages"].find({"task_id": task_id, "event_type": "debate.round.0.opinion"}, {"_id": 0, "payload": 1}):
        p = row["payload"]
        entry["agents"][p["agent"]] = [{"listing": made.get(r["property_id"]), "score": r["score"], "factors": r.get("factors"), "flags": r.get("flags")}
                                       for r in p["ranking"]]
    for row in mongo["debate_messages"].find({"task_id": task_id, "event_type": "debate.round.2.response", "payload.agent": "auditor"}, {"_id": 0, "payload": 1}):
        entry["auditor_response"] = row["payload"].get("answer"); entry["auditor_findings"] = (row["payload"].get("factors_considered") or {}).get("findings")
    for row in mongo["debate_messages"].find({"task_id": task_id, "event_type": "debate.round.2.vote"}, {"_id": 0, "payload": 1}):
        p = row["payload"]; entry.setdefault("votes", {})[p["agent"]] = {"vote": p["vote"], "chose": made.get(p.get("chosen_property_id"))}
    out["cases"][case_id] = entry
print(json.dumps(out, indent=2, default=str))
