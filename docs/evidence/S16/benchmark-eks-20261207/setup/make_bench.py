"""Render an isolated copy of the EKS deployment in namespace airbnb-bench for the 50-request benchmark.

Same images and settings as namespace airbnb, except: no Ollama (the parser uses its rules, as in every earlier
benchmark run), no frontend or load balancer, MongoDB database rental_benchmark. Prints a JSON list of manifests.
"""
import importlib.util
import json
import subprocess
import sys

import yaml

REPO, NS = sys.argv[1], "airbnb-bench"
spec = importlib.util.spec_from_file_location("render_apps", f"{REPO}/infrastructure/eks/render_apps.py")
render = importlib.util.module_from_spec(spec)
spec.loader.exec_module(render)
render.NAMESPACE = NS

docs = []
for doc in yaml.safe_load_all(open(f"{REPO}/infrastructure/eks/k8s/infra.yaml")):
    if doc["kind"] in ("StorageClass", "Job") or doc["metadata"]["name"].startswith("ollama"):
        continue
    doc["metadata"]["namespace"] = NS
    if doc["kind"] == "ConfigMap":
        doc["data"]["MONGO_DB"] = "rental_benchmark"
        doc["data"]["OLLAMA_URL"] = "http://ollama-not-deployed:11434"   # unreachable on purpose: rules parser
    docs.append(doc)

live = json.loads(subprocess.check_output(["kubectl", "--context", "airbnb-prototype", "-n", "airbnb", "get",
                                           "deploy", "booking-service", "-o", "json"]))
image = live["spec"]["template"]["spec"]["containers"][0]["image"]
for row in render.processes():
    docs.append(render.deployment(row, image))
    if row.get("port"):
        docs.append(render.service(row["name"], row["port"]))
docs.append(render.topics_job(image))
for cm in ("mysql-init", "mongo-init"):
    c = json.loads(subprocess.check_output(["kubectl", "--context", "airbnb-prototype", "-n", "airbnb", "get", "cm", cm, "-o", "json"]))
    docs.append({"apiVersion": "v1", "kind": "ConfigMap", "metadata": {"name": cm, "namespace": NS}, "data": c["data"]})
print(json.dumps({"apiVersion": "v1", "kind": "List", "items": docs}))
