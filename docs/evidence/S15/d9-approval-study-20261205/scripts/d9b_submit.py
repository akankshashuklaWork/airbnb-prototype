"""D9 redo helper: submits the study requests and lists links. It does NOT approve, edit or reject anything."""
import getpass, json, time, uuid, html, urllib.request, urllib.error

USER_API, AI_API, WEB = "http://127.0.0.1:8001", "http://127.0.0.1:8007", "http://localhost:5173"
MON = {"02": "Feb", "03": "Mar", "04": "Apr"}
import sys
EXTRA = "--extra" in sys.argv
# city, guests, budget per night, extra wording, check-in, check-out (2027)
SPECS = [
 ("San Jose", 2, 250, ", with parking and a kitchen, rating 4.5+", "02-05", "02-07"),
 ("San Jose", 1, 100, ", with wifi", "02-05", "02-08"),
 ("San Jose", 4, 300, ", with a pool", "02-12", "02-15"),
 ("San Jose", 2, 160, ", with a workspace", "02-19", "02-21"),
 ("San Jose", 2, 200, ", with a washer and a dryer", "02-26", "03-01"),
 ("San Jose", 6, 260, ", with a barbecue", "03-05", "03-08"),
 ("San Jose", 2, 140, ", with air conditioning and a gym", "03-12", "03-14"),
 ("San Francisco", 2, 250, ", with a kitchen and a washer", "02-05", "02-08"),
 ("San Francisco", 1, 120, ", with a workspace", "02-12", "02-14"),
 ("San Francisco", 4, 300, ", with parking", "02-19", "02-22"),
 ("San Francisco", 2, 200, ", with a balcony", "02-26", "03-01"),
 ("San Francisco", 2, 240, ", with a gym", "03-05", "03-07"),
 ("San Francisco", 2, 180, ", with a tv", "03-12", "03-15"),
 ("Santa Cruz", 2, 200, ", with a hot tub", "02-05", "02-07"),
 ("Santa Cruz", 4, 320, ", with parking and a barbecue", "02-12", "02-15"),
 ("Santa Cruz", 1, 100, ", with parking", "02-19", "02-21"),
 ("Santa Cruz", 2, 170, ", with a kitchen", "02-26", "02-28"),
 ("Santa Cruz", 2, 150, ", with a fireplace", "03-05", "03-07"),
 ("Los Angeles", 2, 200, ", with air conditioning and a washer", "02-05", "02-08"),
 ("Los Angeles", 4, 400, ", with parking and a balcony", "02-12", "02-14"),
 ("Los Angeles", 1, 80, ", with a workspace", "02-19", "02-22"),
 ("Los Angeles", 2, 220, ", with a gym", "02-26", "03-01"),
 ("Los Angeles", 2, 200, ", with a pool", "03-05", "03-07"),
 ("Los Angeles", 2, 150, ", with a kitchen", "03-12", "03-14"),
 ("San Diego", 4, 280, ", with a washer and a barbecue", "02-05", "02-07"),
 ("San Diego", 2, 200, ", with a gym", "02-12", "02-15"),
 ("San Diego", 2, 300, ", with a balcony and parking", "02-19", "02-21"),
 ("San Diego", 4, 550, ", with a pool and a hot tub", "02-26", "03-01"),
 ("San Diego", 2, 180, ", with parking", "03-05", "03-08"),
 ("San Diego", 2, 250, ", with a fireplace", "03-12", "03-14"),
 ("South Lake Tahoe", 4, 300, ", with a hot tub and a fireplace", "02-05", "02-08"),
 ("South Lake Tahoe", 2, 250, ", with a barbecue", "02-12", "02-14"),
 ("South Lake Tahoe", 2, 180, ", with a pool", "02-19", "02-22"),
 ("South Lake Tahoe", 4, 220, ", with a washer", "02-26", "03-01"),
 ("San Jose", 2, 130, ", with parking and a workspace", "03-19", "03-21"),
 ("San Francisco", 2, 100, ", with a kitchen", "03-19", "03-21"),
]

def when(md):
    m, d = md.split("-"); return f"{MON[m]} {int(d)}, 2027"

EXTRA_SPECS = [
 ("San Jose", 2, 220, ", with a kitchen", "03-26", "03-28"),
 ("San Jose", 3, 250, ", with parking", "04-02", "04-05"),
 ("San Francisco", 2, 280, ", with a washer", "03-26", "03-29"),
 ("Los Angeles", 2, 250, ", with air conditioning", "03-26", "03-28"),
 ("San Diego", 2, 280, ", with a kitchen", "03-26", "03-29"),
 ("Santa Cruz", 2, 300, ", with parking", "03-26", "03-28"),
]
if EXTRA: SPECS = EXTRA_SPECS
REQS = [(f"A stay in {c} for {g} guest{'s' if g > 1 else ''} from {when(a)} to {when(b)}, under ${p} a night{x}.",
         g, f"2027-{a}", f"2027-{b}") for c, g, p, x, a, b in SPECS]

def call(method, url, body=None, token=None):
    h = {"content-type": "application/json"}
    if token: h["authorization"] = f"Bearer {token}"
    if method == "POST": h["Idempotency-Key"] = "d9b-" + uuid.uuid4().hex
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as r: return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read() or b"{}")
        except Exception: return e.code, {}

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

email = input("Guest email: ").strip(); pw = getpass.getpass("Guest password (hidden): ")
s, d = call("POST", USER_API + "/auth/login", {"email": email, "password": pw, "role": "guest"})
token = find(d, "token")
if not token: raise SystemExit(f"Login failed ({s}): {d}")
rows, BATCH = [], 4
for i in range(0, len(REQS), BATCH):
    batch = []
    for text, g, ci, co in REQS[i:i+BATCH]:
        s, d = call("POST", AI_API + "/ai/requests", {"request_text": text}, token)
        tid = find(d, "task_id")
        print(("sent  " if tid else f"FAILED {s} ") + text); batch.append((text, g, ci, co, tid))
    for text, g, ci, co, tid in batch:
        rec, state = None, None
        for _ in range(90):
            if not tid: break
            _, t = call("GET", f"{AI_API}/ai/tasks/{tid}", token=token); state = find(t, "state") or find(t, "status")
            if state in ("AWAITING_APPROVAL", "COMPLETED", "FAILED", "TIMED_OUT"): break
            time.sleep(2)
        if tid:
            _, r = call("GET", f"{AI_API}/ai/results/{tid}", token=token); rec = find(r, "recommended_property_id")
        rows.append((text, g, ci, co, tid, state, rec)); print(f"  -> {state}  {rec or 'no recommendation'}")
usable = [r for r in rows if r[6]]
def tr(n, text, g, ci, co, tid, rec):
    return (f"<tr><td>{n}</td><td>{html.escape(text)}</td><td><a target=study href='{WEB}/assistant/{tid}'>request</a></td>"
            f"<td><a target=study href='{WEB}/property/{rec}?guests={g}&check_in={ci}&check_out={co}'>place</a></td></tr>")
if EXTRA:
    page = open(".run/d9b_links.html").read()
    start = page.count("<tr><td>")
    add = "".join(tr(start + n, text, g, ci, co, tid, rec) for n, (text, g, ci, co, tid, state, rec) in enumerate(usable, 1))
    page = page.replace("</table>", add + "</table>")
    page = page.replace(f"{start} recommendations to decide", f"{start + len(usable)} recommendations to decide")
    open(".run/d9b_links.html", "w").write(page)
else:
    with open(".run/d9b_links.html", "w") as f:
        f.write("<meta charset=utf-8><style>body{font:15px sans-serif;margin:30px}td{padding:6px 10px;border-bottom:1px solid #ddd}</style>")
        f.write(f"<h2>Approval study redo: {len(usable)} recommendations to decide</h2>"
                "<p>Open the request, open the place, check city, guests, price and every amenity asked for, then Approve, Edit or Reject yourself. Always write a reason for an edit or a rejection.</p><table>")
        f.write("".join(tr(n, text, g, ci, co, tid, rec) for n, (text, g, ci, co, tid, state, rec) in enumerate(usable, 1)))
        f.write("</table>")
print(f"\nDone: {len(usable)} with a recommendation, {len(rows)-len(usable)} without. Open .run/d9b_links.html")
