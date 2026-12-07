"""Print the manifests of the benchmark namespace `airbnb-bench`, a copy of the demo deployment for measurements.

    python infrastructure/eks/bench/make_bench.py | kubectl --context airbnb-prototype apply -f -

Same 28 processes and the same Kafka, MySQL, MongoDB and Redis as namespace `airbnb`, with these differences, all as
they were for the 2026-12-07 JMeter run (docs/evidence/perf/four-configs-eks-20261207/):
  - MongoDB database `rental_benchmark`; its own Kafka, MySQL, MongoDB and Redis, so the demo's data is never touched
  - no frontend and no load balancer
  - Ollama on the temporary 16-vCPU node (nodegroup.yaml: label and taint `bench-ollama`), 14 CPUs and 12 GiB requested
  - AI_REFLECTION "on" written out (the default), AI_FAULT_INJECTION "1" as in the demo
The Secret `app-secrets` is not printed: run.sh creates it once with generated values (MySQL keeps the first ones).
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import yaml

EKS = Path(__file__).resolve().parents[1]
NS, CONTEXT = "airbnb-bench", "airbnb-prototype"

spec = importlib.util.spec_from_file_location("render_apps", EKS / "render_apps.py")
render = importlib.util.module_from_spec(spec)
spec.loader.exec_module(render)
render.NAMESPACE = NS


def kubectl_json(*args: str) -> dict:
    return json.loads(subprocess.check_output(["kubectl", "--context", CONTEXT, *args, "-o", "json"]))


def main() -> None:
    docs = []
    for doc in yaml.safe_load_all((EKS / "k8s" / "infra.yaml").read_text()):
        if doc["kind"] == "StorageClass":
            continue
        doc["metadata"]["namespace"] = NS
        if doc["kind"] == "ConfigMap":
            doc["data"] |= {"MONGO_DB": "rental_benchmark", "AI_REFLECTION": "on"}
        if doc["kind"] == "Deployment" and doc["metadata"]["name"] == "ollama":
            pod = doc["spec"]["template"]["spec"]
            pod["nodeSelector"] = {"role": "bench-ollama"}
            pod["tolerations"] = [{"key": "bench-ollama", "operator": "Equal", "value": "true", "effect": "NoSchedule"}]
            pod["containers"][0]["resources"] = {"requests": {"cpu": "14", "memory": "12Gi"}, "limits": {"memory": "24Gi"}}
        docs.append(doc)
    # the backend image the demo namespace runs, so both namespaces run the same code
    live = kubectl_json("-n", "airbnb", "get", "deploy", "booking-service")
    image = live["spec"]["template"]["spec"]["containers"][0]["image"]
    if len(sys.argv) > 1:
        image = sys.argv[1]
    for row in render.processes():
        docs.append(render.deployment(row, image))
        if row.get("port"):
            docs.append(render.service(row["name"], row["port"]))
    docs.append(render.topics_job(image))
    for name in ("mysql-init", "mongo-init"):
        data = kubectl_json("-n", "airbnb", "get", "configmap", name)["data"]
        docs.append({"apiVersion": "v1", "kind": "ConfigMap", "metadata": {"name": name, "namespace": NS}, "data": data})
    print(json.dumps({"apiVersion": "v1", "kind": "List", "items": docs}))


if __name__ == "__main__":
    main()
