"""Print the Kubernetes manifests for every application process, the topic Job and the frontend.

    python infrastructure/eks/render_apps.py --backend IMAGE --frontend IMAGE --web-cidr 1.2.3.4/32 | kubectl apply -f -

The process list is read from the SERVICES table in scripts/run_services.sh, the one that `make services-up` uses on a
laptop, so a process added there is deployed here too and the two can never disagree about what runs. Each row becomes a
Deployment running the shared backend image with that row's command; a row with a health URL also gets a ClusterIP
Service (its stable DNS name) and a readiness probe on that URL.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NAMESPACE = "airbnb"


def processes() -> list[dict]:
    text = (ROOT / "scripts" / "run_services.sh").read_text()
    table = re.search(r'^SERVICES="\n(.*?)^"', text, re.S | re.M).group(1)
    rows = []
    for line in filter(None, (raw.strip() for raw in table.splitlines())):
        name, folder, args, url = line.split("|")
        argv = args.split()
        port = path = None
        if url != "-":
            port, path = re.fullmatch(r"http://127\.0\.0\.1:(\d+)(/\S*)", url).groups()
            argv += ["--host", "0.0.0.0"]  # uvicorn listens on 127.0.0.1 by default: unreachable from other pods
        rows.append({"name": name, "folder": folder, "argv": argv, "port": int(port) if port else None, "path": path})
    return rows


def env_from() -> list[dict]:
    return [{"configMapRef": {"name": "app-config"}}, {"secretRef": {"name": "app-secrets"}}]


def deployment(row: dict, image: str) -> dict:
    container = {
        "name": row["name"], "image": image, "workingDir": f"/app/{row['folder']}",
        "command": ["python", *row["argv"]], "envFrom": env_from(),
        "resources": {"requests": {"cpu": "20m", "memory": "128Mi"}, "limits": {"memory": "768Mi"}},
    }
    if row["port"]:
        container["ports"] = [{"containerPort": row["port"]}]
        container["readinessProbe"] = {"httpGet": {"path": row["path"], "port": row["port"]}, "periodSeconds": 5}
    labels = {"app": row["name"]}
    return {
        "apiVersion": "apps/v1", "kind": "Deployment",
        "metadata": {"name": row["name"], "namespace": NAMESPACE, "labels": labels},
        "spec": {"replicas": 1, "selector": {"matchLabels": labels},
                 "template": {"metadata": {"labels": labels}, "spec": {"containers": [container]}}},
    }


def service(name: str, port: int, **spec) -> dict:
    return {"apiVersion": "v1", "kind": "Service", "metadata": {"name": name, "namespace": NAMESPACE, **spec.pop("meta", {})},
            "spec": {"selector": {"app": name}, "ports": [{"port": port, "targetPort": spec.pop("target", port)}], **spec}}


def topics_job(image: str) -> dict:
    return {
        "apiVersion": "batch/v1", "kind": "Job", "metadata": {"name": "create-topics", "namespace": NAMESPACE},
        "spec": {"backoffLimit": 20, "template": {"spec": {"restartPolicy": "OnFailure", "containers": [{
            "name": "create-topics", "image": image, "workingDir": "/app", "envFrom": env_from(),
            "command": ["python", "scripts/create_topics.py"]}]}}},
    }


def frontend(image: str, web_cidr: str) -> list[dict]:
    labels = {"app": "frontend"}
    pod = {"containers": [{"name": "frontend", "image": image, "ports": [{"containerPort": 80}],
                           "readinessProbe": {"httpGet": {"path": "/", "port": 80}, "periodSeconds": 5},
                           "resources": {"requests": {"cpu": "20m", "memory": "32Mi"}, "limits": {"memory": "128Mi"}}}]}
    return [
        {"apiVersion": "apps/v1", "kind": "Deployment", "metadata": {"name": "frontend", "namespace": NAMESPACE},
         "spec": {"replicas": 1, "selector": {"matchLabels": labels},
                  "template": {"metadata": {"labels": labels}, "spec": pod}}},
        service("frontend", 80, type="LoadBalancer", loadBalancerSourceRanges=[web_cidr],
                meta={"annotations": {"service.beta.kubernetes.io/aws-load-balancer-connection-idle-timeout": "3600"}}),
    ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", required=True)
    parser.add_argument("--frontend", required=True)
    parser.add_argument("--web-cidr", required=True, help="who may open the website, e.g. 1.2.3.4/32 or 0.0.0.0/0")
    args = parser.parse_args()
    docs = [topics_job(args.backend)]
    for row in processes():
        docs.append(deployment(row, args.backend))
        if row["port"]:
            docs.append(service(row["name"], row["port"]))
    docs += frontend(args.frontend, args.web_cidr)
    print("\n---\n".join(json.dumps(doc) for doc in docs))  # JSON is valid YAML: no PyYAML needed to render


if __name__ == "__main__":
    main()
