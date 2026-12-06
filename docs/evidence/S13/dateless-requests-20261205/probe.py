"""Send the brief's example request and the short form through the live stack and print what the guest gets."""
import json, sys, time, uuid
import httpx
from app.harness.debate_check import Api, wait_for_states

REQUESTS = {
    "brief 7.1 example (no dates)": "I need a two-night stay in San Jose for two people, under $250 per night, with parking and a kitchen",
    "short form (no year)": "San Jose, 2 guests, Dec 15 to Dec 17, under $250 per night, parking and kitchen",
}
out = {"label": sys.argv[1], "results": {}}
with httpx.Client(timeout=15.0) as client:
    api = Api(client, "http://127.0.0.1:8001", "http://127.0.0.1:8002", "http://127.0.0.1:8007")
    run = str(int(time.time()))
    guest = api.person("guest", {"first_name": "Dateless", "last_name": f"Probe{run[-6:]}"}, run)
    for name, text in REQUESTS.items():
        task_id = api.post(f"{api.ai_url}/ai/requests", {"request_text": text}, token=guest["token"],
                           key=f"probe-{uuid.uuid4()}", expect=202)["task_id"]
        [state] = wait_for_states(api, [guest], [task_id], 60.0)
        task = api.get(f"{api.ai_url}/ai/tasks/{task_id}", guest["token"])
        entry = {"request_text": text, "task_id": task_id, "trace_id": task["trace_id"], "state": state,
                 "requirements": task.get("requirements"), "warnings": task.get("warnings")}
        if task.get("result_available"):
            final = api.get(f"{api.ai_url}/ai/results/{task_id}", guest["token"])["final"]
            entry["final"] = {k: final.get(k) for k in ("outcome", "recommended_property_id", "confidence",
                                                      "decision_rule_applied", "limitations", "missing_agents")}
        out["results"][name] = entry
print(json.dumps(out, indent=2, default=str))
