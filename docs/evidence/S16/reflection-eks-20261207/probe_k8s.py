"""Send a request for a HOUSE through the live stack and print what reflection did in the matcher and the risk agent."""
import json, sys, time, uuid
import httpx
from pymongo import MongoClient
from app.harness.debate_check import Api, wait_for_states

TEXT = sys.argv[2]
out = {"label": sys.argv[1], "request_text": TEXT}
db = MongoClient("mongodb://mongo:27017")["rental_benchmark"]
with httpx.Client(timeout=15.0) as client:
    api = Api(client, "http://user-service:8001", "http://property-service:8002", "http://ai-service:8007")
    run = str(int(time.time()))
    guest = api.person("guest", {"first_name": "Reflect", "last_name": f"Probe{run[-6:]}"}, run)
    task_id = api.post(f"{api.ai_url}/ai/requests", {"request_text": TEXT}, token=guest["token"],
                       key=f"probe-{uuid.uuid4()}", expect=202)["task_id"]
    [state] = wait_for_states(api, [guest], [task_id], 90.0)
    task = api.get(f"{api.ai_url}/ai/tasks/{task_id}", guest["token"])
    out |= {"task_id": task_id, "trace_id": task["trace_id"], "state": state,
            "requirements": task.get("requirements"), "warnings": task.get("warnings")}
    final = api.get(f"{api.ai_url}/ai/results/{task_id}", guest["token"])["final"]
    out["final"] = {k: final.get(k) for k in ("outcome", "recommended_property_id", "runner_up_property_id", "confidence")}
pool = db["property_pools"].find_one({"task_id": task_id}, {"_id": 0, "properties": 1})
types = {p["property_id"]: p.get("property_type") for p in pool["properties"]}
out["pool"] = {"size": len(types), "types": {t: sum(1 for v in types.values() if v == t) for t in sorted(set(types.values()), key=str)}}
out["recommended_type"] = types.get(out["final"]["recommended_property_id"])
for agent in ("matcher", "risk", "value"):
    row = db["debate_messages"].find_one({"task_id": task_id, "event_type": "debate.round.0.opinion", "payload.agent": agent},
                                         {"_id": 0, "payload": 1, "seq": 1, "idempotency_key": 1})
    p = row["payload"]
    refl = p.get("reflection") or {}
    out[agent] = {"message_seq": row.get("seq"), "agent_version": p.get("agent_version"), "top1": p.get("top1"),
                  "top1_type": types.get(p.get("top1")), "ranked": len(p.get("ranking", [])),
                  "ranked_types": [types.get(x["property_id"]) for x in p.get("ranking", [])],
                  "reflection": {"cycles": refl.get("cycles"), "action": refl.get("action"), "reason": refl.get("reason"),
                                 "first_pass": [{"check": c.get("name"), "passed": c.get("passed"), "note": c.get("note")}
                                                for c in refl.get("checks", [])],
                                 "revision": refl.get("revision")}}
print(json.dumps(out, indent=2, default=str))
