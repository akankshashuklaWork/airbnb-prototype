"""Fact sheet for the approval study: compares each recommended place with its request. It decides nothing."""
import re, html, json, getpass, urllib.request, urllib.error
def find(obj, key):
    if isinstance(obj, dict):
        if key in obj: return obj[key]
        for v in obj.values():
            r = find(v, key)
            if r is not None: return r
    if isinstance(obj, list):
        for v in obj:
            r = find(v, key)
            if r is not None: return r
    return None
def post(url, body):
    r = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"content-type": "application/json"}, method="POST")
    return json.loads(urllib.request.urlopen(r, timeout=10).read())
def prop(pid):
    p = post("http://127.0.0.1:8002/properties/get", {"property_id": pid}); return p.get("data", p)
email = input("Guest email (the one who sent the requests): ").strip(); pw = getpass.getpass("Password (hidden): ")
token = find(post("http://127.0.0.1:8001/auth/login", {"email": email, "password": pw, "role": "guest"}), "token")
def result(tid):
    r = urllib.request.Request(f"http://127.0.0.1:8007/ai/results/{tid}", headers={"authorization": f"Bearer {token}"})
    return json.loads(urllib.request.urlopen(r, timeout=10).read())
AMEN = {"wifi": "wifi", "kitchen": "kitchen", "parking": "parking", "pool": "pool", "air conditioning": "air_conditioning",
        "washer": "washer", "dryer": "dryer", "workspace": "workspace", "gym": "gym", "tv": "tv", "hot tub": "hot_tub",
        "barbecue": "bbq", "balcony": "balcony", "fireplace": "fireplace"}
page = open(".run/d9b_links.html").read()
rows = re.findall(r"<tr><td>(\d+)</td><td>(.*?)</td><td>(<a.*?</a>)</td><td>(<a.*?/property/(property-[0-9a-f-]+).*?</a>)</td></tr>", page)
out = []
for n, text, req_link, place_link, pid in rows:
    t = html.unescape(text)
    p = prop(pid)
    tid = re.search(r"/assistant/(task-[0-9a-f-]+)", req_link).group(1)
    alt_id = find(result(tid), "runner_up_property_id")
    alt = prop(alt_id) if alt_id else None
    city = re.search(r"A stay in (.+?) for", t).group(1)
    guests = int(re.search(r"for (\d+) guest", t).group(1))
    budget = float(re.search(r"under \$(\d+)", t).group(1))
    asked = [v for k, v in AMEN.items() if re.search(rf"\b{k}\b", t.split("a night", 1)[1])]
    has = set(p.get("amenities") or [])
    price = float(p.get("nightly_price") or 0)
    cap = p.get("max_guests") or p.get("capacity") or p.get("guests")
    pcity = p.get("city", "")
    missing = [a for a in asked if a not in has]
    rating = re.search(r"rating ([\d.]+)", t)
    rating_ok = (float(p.get("average_rating") or p.get("rating") or 0) >= float(rating.group(1))) if rating else None
    issues = []
    if city.lower() not in pcity.lower(): issues.append(f"city is {pcity}")
    if cap and int(cap) < guests: issues.append(f"fits only {cap}")
    if price > budget: issues.append(f"over budget by ${price - budget:.0f} ({100 * (price - budget) / budget:.0f}%)")
    if missing: issues.append("missing " + ", ".join(m.replace('_', ' ') for m in missing))
    if rating_ok is False: issues.append("rating below asked")
    alt_txt = "none reported"
    if alt:
        a_missing = [a for a in asked if a not in set(alt.get("amenities") or [])]
        a_price = float(alt.get("nightly_price") or 0)
        a_issues = ([f"over budget ${a_price - budget:.0f}"] if a_price > budget else []) + (["missing " + ", ".join(a_missing)] if a_missing else []) + ([f"fits only {alt.get('capacity')}"] if int(alt.get("capacity") or 99) < guests else [])
        alt_txt = f"{alt.get('title')}, ${a_price:.0f}, {alt.get('capacity')} guests, rated {alt.get('rating')}: " + ("also matches" if not a_issues else "; ".join(a_issues))
    out.append((n, t, req_link, place_link, p.get("title", pid) + f" (rated {p.get('rating')})", pcity, price, budget, cap, guests, issues, alt_txt))
css = "body{font:14px sans-serif;margin:24px}td,th{padding:6px 8px;border-bottom:1px solid #ddd;vertical-align:top;text-align:left}.ok{color:#137333;font-weight:600}.bad{color:#b3261e;font-weight:600}"
with open(".run/d9b_check.html", "w") as f:
    f.write(f"<meta charset=utf-8><style>{css}</style><h2>Approval study fact sheet ({len(out)} rows)</h2>"
            "<p>Facts only. You decide Approve, Edit or Reject in the app, and write a reason for every edit and rejection.</p>"
            "<table><tr><th>#</th><th>Request</th><th>Recommended</th><th>Price / budget</th><th>Guests</th><th>Check</th><th>Alternative</th><th></th><th></th></tr>")
    for n, t, rl, pl, title, pcity, price, budget, cap, guests, issues, alt_txt in out:
        chk = "<span class=ok>all match</span>" if not issues else "<span class=bad>" + html.escape("; ".join(issues)) + "</span>"
        f.write(f"<tr><td>{n}</td><td>{html.escape(t)}</td><td>{html.escape(title)}<br><small>{html.escape(pcity)}</small></td>"
                f"<td>${price:.0f} / ${budget:.0f}</td><td>{cap} / {guests}</td><td>{chk}</td><td><small>{html.escape(alt_txt)}</small></td><td>{rl}</td><td>{pl}</td></tr>")
    f.write("</table>")
print(f"{len(out)} rows; {sum(1 for o in out if not o[-2])} all match, {sum(1 for o in out if o[-2])} with an issue. Open .run/d9b_check.html")
