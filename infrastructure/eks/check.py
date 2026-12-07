"""Check that the live EKS deployment still matches the files in this folder. Prints OK or DRIFT per item; exit 1 on drift.

    AWS_PROFILE=airbnb-prototype python3 infrastructure/eks/check.py

What it compares (repo file -> live):
  cluster.yaml        Kubernetes version, add-on versions, node group type, size, node image release
  k8s/infra.yaml      `kubectl diff` (would an apply change anything?) and the image digest every pod really runs
  render_apps.py      `kubectl diff` for the 28 processes and the frontend, rendered with the live image tag and web CIDR
  (no file)           env set by hand on a Deployment (`kubectl set env`): `kubectl diff` cannot see it, an apply keeps
                      it, so it is the drift that silently survives; settings belong in app-config instead
  ECR                 both repositories exist and hold the tag the pods run
Standard library only, plus the aws and kubectl commands.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLUSTER, REGION, NS = "airbnb-prototype", "us-east-2", "airbnb"
problems: list[str] = []


def sh(*args: str, ok_codes: tuple[int, ...] = (0,)) -> str:
    done = subprocess.run(args, capture_output=True, text=True)
    if done.returncode not in ok_codes:
        sys.exit(f"command failed: {' '.join(args)}\n{done.stderr.strip()}")
    return done.stdout


def aws(*args: str) -> dict:
    return json.loads(sh("aws", "--region", REGION, *args, "--output", "json"))


def kube(*args: str, ok_codes: tuple[int, ...] = (0,)) -> str:
    return sh("kubectl", "--context", CLUSTER, *args, ok_codes=ok_codes)


def report(name: str, expected, actual) -> None:
    good = expected == actual
    print(f"{'OK   ' if good else 'DRIFT'} {name}: {actual}" + ("" if good else f" (repo says {expected})"))
    if not good:
        problems.append(name)


def check_cluster() -> None:
    text = (HERE / "cluster.yaml").read_text()
    want = lambda pattern: re.search(pattern, text, re.M).group(1)  # noqa: E731
    cluster = aws("eks", "describe-cluster", "--name", CLUSTER)["cluster"]
    report("Kubernetes version", want(r'^\s+version: "([\d.]+)"'), cluster["version"])
    for name, version in re.findall(r"- name: ([\w-]+)[^\n]*\n\s+version: (\S+)", text):
        live = aws("eks", "describe-addon", "--cluster-name", CLUSTER, "--addon-name", name)["addon"]["addonVersion"]
        report(f"add-on {name}", version, live)
    group = aws("eks", "describe-nodegroup", "--cluster-name", CLUSTER, "--nodegroup-name", "workers")["nodegroup"]
    report("node instance type", [want(r"instanceType: (\S+)")], group["instanceTypes"])
    report("node image release", want(r'releaseVersion: "([^"]+)"'), group["releaseVersion"])
    scaling = group["scalingConfig"]
    report("node count min/desired/max",
           [int(want(r"minSize: (\d+)")), int(want(r"desiredCapacity: (\d+)")), int(want(r"maxSize: (\d+)"))],
           [scaling["minSize"], scaling["desiredSize"], scaling["maxSize"]])


def check_kubernetes() -> tuple[str, str]:
    deployments = json.loads(kube("-n", NS, "get", "deploy", "-o", "json"))["items"]
    image = next(d for d in deployments if d["metadata"]["name"] == "booking-service")
    backend = image["spec"]["template"]["spec"]["containers"][0]["image"]
    frontend = next(d for d in deployments if d["metadata"]["name"] == "frontend")["spec"]["template"]["spec"]["containers"][0]["image"]
    service = json.loads(kube("-n", NS, "get", "service", "frontend", "-o", "json"))
    web_cidr = service["spec"]["loadBalancerSourceRanges"][0]
    print(f"INFO  load balancer open to {web_cidr}, idle timeout "
          f"{service['metadata']['annotations'].get('service.beta.kubernetes.io/aws-load-balancer-connection-idle-timeout')} s")

    hand_set = {d["metadata"]["name"]: [e["name"] for e in d["spec"]["template"]["spec"]["containers"][0].get("env", [])]
                for d in deployments if d["spec"]["template"]["spec"]["containers"][0].get("env")}
    report("env set by hand on Deployments", {}, hand_set)

    rendered = sh(sys.executable, str(HERE / "render_apps.py"), "--backend", backend, "--frontend", frontend,
                  "--web-cidr", web_cidr)
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as apps:
        apps.write(rendered)
    # Jobs are one-off tasks and immutable once created (deploy.sh recreates them), so they are not compared.
    infra = "\n---\n".join(doc for doc in (HERE / "k8s" / "infra.yaml").read_text().split("\n---\n") if "kind: Job" not in doc)
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as infra_file:
        infra_file.write(infra)
    apps_only = "\n---\n".join(doc for doc in rendered.split("\n---\n") if '"kind": "Job"' not in doc)
    with open(apps.name, "w") as handle:
        handle.write(apps_only)
    for label, path in (("k8s/infra.yaml", infra_file.name), ("rendered apps", apps.name)):
        diff = kube("diff", "-f", path, ok_codes=(0, 1))   # 1 = differences found
        changed = sorted(set(re.findall(r"^diff -u -N \S+/([^/\s]+)\s", diff, re.M)))
        report(f"kubectl diff {label}", [], changed)
    os.unlink(apps.name)
    os.unlink(infra_file.name)

    pinned = dict(re.findall(r"image: ([\w./-]+)(?::[\w.-]+)?@(sha256:[0-9a-f]{64})", (HERE / "k8s" / "infra.yaml").read_text()))
    running = {}
    for pod in json.loads(kube("-n", NS, "get", "pods", "-o", "json"))["items"]:
        for status in pod["status"].get("containerStatuses", []):
            # imageID is always "<repository>@sha256:..."; the image field can be a bare local id on some runtimes
            name = status["imageID"].split("@")[0].replace("docker.io/library/", "").replace("docker.io/", "")
            if name in pinned:
                running.setdefault(name, set()).add(status["imageID"].split("@")[-1])
    for name, digest in sorted(pinned.items()):
        report(f"image {name}", [digest[:19]], sorted(d[:19] for d in running.get(name, {"(no pod)"})))
    return backend, frontend


def check_ecr(backend: str, frontend: str) -> None:
    for image in (backend, frontend):
        repo, tag = image.split("/", 1)[1].rsplit(":", 1)
        tags = aws("ecr", "describe-images", "--repository-name", repo, "--image-ids", f"imageTag={tag}")
        report(f"ECR {repo}:{tag} present", True, bool(tags["imageDetails"]))


def main() -> None:
    check_cluster()
    backend, frontend = check_kubernetes()
    check_ecr(backend, frontend)
    print(f"\n{'No drift: the live deployment matches the repo.' if not problems else f'{len(problems)} item(s) drifted.'}")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
