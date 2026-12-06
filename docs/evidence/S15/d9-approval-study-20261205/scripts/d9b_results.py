"""Reads the decisions made in the app (MongoDB rental_mongo.approvals) for the redo rows. Read-only."""
import re, csv, html, json, urllib.request
from collections import Counter
from pymongo import MongoClient
page = open(".run/d9b_links.html").read()
rows = re.findall(r"<tr><td>(\d+)</td><td>(.*?)</td>.*?/assistant/(task-[0-9a-f-]+).*?/property/(property-[0-9a-f-]+)", page)
db = MongoClient("mongodb://127.0.0.1:27017", serverSelectionTimeoutMS=5000)["rental_mongo"]
out, counts = [], Counter()
for n, text, tid, pid in rows:
    text = html.unescape(text)
    a = db.approvals.find_one({"task_id": tid}, {"_id": 0}, sort=[("created_datetime", -1)]) or {}
    f = a.get("fields") or {}
    req = urllib.request.Request("http://127.0.0.1:8002/properties/get", data=json.dumps({"property_id": pid}).encode(),
                                 headers={"content-type": "application/json"}, method="POST")
    p = json.loads(urllib.request.urlopen(req, timeout=10).read()); p = p.get("data", p)
    budget = float(re.search(r"under \$(\d+)", text).group(1))
    decision = a.get("decision", "NOT DECIDED")
    counts[decision] += 1
    out.append({"row": n, "request": text, "task_id": tid, "trace_id": a.get("trace_id", ""), "recommended_property_id": pid,
                "title": p.get("title", ""), "nightly_price": p.get("nightly_price"), "budget": budget,
                "over_budget": float(p.get("nightly_price") or 0) > budget, "decision": decision,
                "reason_category": f.get("reason_category", ""), "reason": f.get("reason") or f.get("note") or "",
                "edited_text": f.get("edited_text", ""), "decided_at": str(a.get("created_datetime", ""))})
with open(".run/d9b_results.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
decided = sum(v for k, v in counts.items() if k != "NOT DECIDED")
print("decisions:", dict(counts), f"| decided: {decided}")
for k in ("APPROVED_AS_IS", "EDITED", "REJECTED"):
    if decided: print(f"  {k}: {counts[k]} ({100*counts[k]/decided:.0f}%)")
missing = [r["row"] for r in out if r["decision"] in ("EDITED", "REJECTED") and not r["reason"]]
print("edits/rejections without a written reason:", missing or "none")
print("\nrow decision        price/budget  reason")
for r in out: print(f"{r['row']:>3} {r['decision']:<15} {float(r['nightly_price'] or 0):>6.2f}/{r['budget']:<5.0f} {r['reason'][:60]}")
print("\nsaved .run/d9b_results.csv")
