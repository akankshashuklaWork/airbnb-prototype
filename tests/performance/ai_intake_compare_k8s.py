"""The four-configuration AI intake comparison (B, B+S, B+S+K, B+S+K+Other) on Kubernetes, in its own namespace.

    AWS_PROFILE=airbnb-prototype python tests/performance/ai_intake_compare_k8s.py --out ~/perf-results/k8s-four-configs \
        --namespace airbnb-bench --before-image REGISTRY/...backend:OLD --after-image REGISTRY/...backend:NEW [--only B,Bn]

Same workload and summary as `ai_intake_compare.py` (JMeter plan `jmeter/ai_intake_load.jmx`, 100 users, 24 texts, a
round trip ends when the parser stage ends), but every configuration is set with kubectl instead of local processes:

  B        1 parser replica, no semantic cache, 1 recorder
  BS       SEMANTIC_CACHE=1
  BSK      BS with 3 parser replicas in one consumer group (ai.requests has 3 partitions)
  BSKO     BSK with 3 recorder replicas (the "Other" of the 2026-11-30 run)
Each runs twice: with the parser code before the change (--before-image: the model thinks before answering, a cache miss
waits for the model) and after it (--after-image, ids ending in n: thinking off, SEMANTIC_MISS=rules so a miss gets the
rules at once and the model fills the cache in the background).

Every cached configuration starts from the same cache: the 8 distinct requests are parsed by the model once, saved, and
restored before each run (the old script warmed once and later runs inherited a bigger cache). JMeter runs in a pod of its
own in the namespace. Parser settings for all: PARSER_TIMEOUT_S=150, PARSER_DEADLINE_S=200; the watchdog's task timeout
900 s. At the end the namespace's deployments are put back (1 parser, 1 recorder, settings removed, original image).
Never point it at the demo namespace: it changes deployments and resets consumer offsets.
"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ai_intake_compare import BASE, PLAN, REWORDED, round_trips, summarize  # noqa: E402

_SHAPES = [
    ("B", "Baseline", {"semantic": False, "parsers": 1, "recorders": 1}),
    ("BS", "SemanticCache", {"semantic": True, "parsers": 1, "recorders": 1}),
    ("BSK", "ThreeConsumers", {"semantic": True, "parsers": 3, "recorders": 1}),
    ("BSKO", "ThreeRecorders", {"semantic": True, "parsers": 3, "recorders": 3}),
]
CONFIGS = ([(cid, label, {**cfg, "code": "before", "miss": None}) for cid, label, cfg in _SHAPES]
           + [(cid + "n", label + "New", {**cfg, "code": "after", "miss": "rules" if cfg["semantic"] else None})
              for cid, label, cfg in _SHAPES])
JMETER_POD = "jmeter-load"
# Pinned: the JDK image and the JMeter release the 2026-12-07 run used; the download is checked against Apache's sha512.
JMETER_IMAGE = "eclipse-temurin@sha256:6685f53f44eb3e4878625c6995e05384066e9d400df2eb18fcc7888740492ec7"  # 21-jre
JMETER_URL = "https://archive.apache.org/dist/jmeter/binaries/apache-jmeter-5.6.3.tgz"
JMETER_SHA512 = ("5978a1a35edb5a7d428e270564ff49d2b1b257a65e17a759d259a9283fc17093"
                 "e522fe46f474a043864aea6910683486340706d745fcdf3db1505fd71e689083")
RUNNER_POD = "intake-runner"
GUEST = "guest-perf-intake"


class Cluster:
    def __init__(self, context: str, namespace: str):
        self.base = ["kubectl", "--context", context, "-n", namespace]

    def run(self, *args: str, stdin: str | None = None, check: bool = True) -> str:
        done = subprocess.run([*self.base, *args], input=stdin, capture_output=True, text=True)
        if check and done.returncode:
            raise SystemExit(f"kubectl {' '.join(args)} failed: {done.stderr.strip()}")
        return done.stdout

    def py(self, code: str) -> str:
        """Python in the helper pod (the backend image, the namespace's settings)."""
        return self.run("exec", "-i", RUNNER_POD, "--", "python", "-", stdin=code)

    def running(self, pod: str) -> bool:
        return self.run("get", "pod", pod, "--ignore-not-found", "-o", "jsonpath={.status.phase}").strip() == "Running"

    def mongo(self, js: str) -> str:
        return self.run("exec", "mongo-0", "--", "mongosh", "--quiet", "rental_benchmark", "--eval", js)

    def kafka(self, *args: str) -> str:
        return self.run("exec", "kafka-0", "--", "/opt/kafka/bin/kafka-consumer-groups.sh", "--bootstrap-server",
                        "localhost:9092", *args, check=False)

    def scale(self, name: str, replicas: int) -> None:
        self.run("scale", f"deploy/{name}", f"--replicas={replicas}")
        self.run("rollout", "status", f"deploy/{name}", "--timeout=300s")
        if replicas == 0:
            for _ in range(60):
                if not self.run("get", "pods", "-l", f"app={name}", "-o", "name"):
                    return
                time.sleep(2)

    def set_env(self, name: str, **values: str | None) -> None:
        pairs = [f"{k}={v}" if v is not None else f"{k}-" for k, v in values.items()]
        self.run("set", "env", f"deploy/{name}", *pairs)


def token(k: Cluster) -> str:
    return k.py("import os, time, jwt\n"
                f"print(jwt.encode({{'sub': '{GUEST}', 'role': 'guest', 'exp': int(time.time()) + 4 * 3600}},"
                " os.environ['JWT_SECRET'], algorithm='HS256'))").strip()


def warm_model(k: Cluster) -> None:
    k.py("import httpx, os\n"
         "u = 'http://ollama:11434'\n"
         "httpx.post(u + '/api/generate', json={'model': os.environ.get('OLLAMA_MODEL', 'qwen3:8b'), 'prompt': 'ok',"
         " 'stream': False, 'keep_alive': '60m'}, timeout=600)\n"
         "httpx.post(u + '/api/embed', json={'model': 'nomic-embed-text', 'input': 'ok', 'keep_alive': '60m'}, timeout=120)\n")


def reset_offsets(k: Cluster, group: str) -> None:
    k.kafka("--group", group, "--all-topics", "--reset-offsets", "--to-latest", "--execute")


def apply(k: Cluster, cfg: dict, parser_image: str) -> None:
    k.scale("agent-parser", 0)
    k.scale("ai-recorder", 0)
    reset_offsets(k, "agent-parser")
    reset_offsets(k, "ai-recorder")
    k.run("set", "image", "deploy/agent-parser", f"agent-parser={parser_image}")
    k.set_env("agent-parser", PARSER_TIMEOUT_S="150", PARSER_DEADLINE_S="200",
              SEMANTIC_CACHE="1" if cfg["semantic"] else None, SEMANTIC_MISS=cfg.get("miss"))
    k.scale("ai-recorder", cfg["recorders"])
    k.scale("agent-parser", cfg["parsers"])
    time.sleep(10)  # consumers join the group and get their partitions


def warm_cache(k: Cluster, tok: str, parser_image: str, snapshot: Path) -> int:
    """Parse the 8 distinct requests with the model (miss mode wait) and keep the cache entries they make."""
    apply(k, {"semantic": True, "miss": None, "parsers": 1, "recorders": 1}, parser_image)
    k.mongo("db.semantic_cache.deleteMany({})")
    done = k.py("import httpx, time, json\n"
                f"texts = {json.dumps(BASE)}\n"
                f"h = {{'Authorization': 'Bearer {tok}'}}\n"
                "n = 0\n"
                "with httpx.Client(base_url='http://ai-service:8007', headers=h, timeout=30) as c:\n"
                "    for t in texts:\n"
                "        r = c.post('/ai/requests', json={'request_text': t}, headers={'Idempotency-Key': f'warm-{time.time_ns()}'})\n"
                "        task = r.json()['data']['task_id']\n"
                "        for _ in range(800):\n"
                "            d = c.get(f'/ai/tasks/{task}').json()['data']\n"
                "            if d['agents']['parser']['status'] == 'COMPLETED':\n"
                "                n += 1\n"
                "                break\n"
                "            time.sleep(0.5)\n"
                "print(n)\n")
    snapshot.write_text(k.mongo("print(EJSON.stringify(db.semantic_cache.find({}, {_id: 0}).toArray()))"))
    return int(done.strip())


def restore_cache(k: Cluster, snapshot: Path) -> int:
    k.mongo("db.semantic_cache.deleteMany({})")
    entries = snapshot.read_text().strip()
    k.mongo(f"db.semantic_cache.insertMany(EJSON.parse({json.dumps(entries)}))")
    return int(k.mongo("print(db.semantic_cache.countDocuments({}))").strip())


def runner_pod(k: Cluster) -> None:
    """A pod on the backend image with the namespace's settings, for the warm-up and token (kept running)."""
    if k.running(RUNNER_POD):
        return
    image = k.run("get", "deploy", "booking-service", "-o", "jsonpath={.spec.template.spec.containers[0].image}")
    spec = {"apiVersion": "v1", "kind": "Pod", "metadata": {"name": RUNNER_POD},
            "spec": {"restartPolicy": "Always", "containers": [{
                "name": "runner", "image": image, "command": ["sleep", "infinity"],
                "envFrom": [{"configMapRef": {"name": "app-config"}}, {"secretRef": {"name": "app-secrets"}}],
                "resources": {"requests": {"cpu": "100m", "memory": "256Mi"}, "limits": {"memory": "1Gi"}}}]}}
    k.run("apply", "-f", "-", stdin=json.dumps(spec))
    k.run("wait", "--for=condition=Ready", f"pod/{RUNNER_POD}", "--timeout=180s")


def jmeter_pod(k: Cluster) -> None:
    if k.running(JMETER_POD):
        return
    install = (f"mkdir -p /work && cd /opt && curl -fsSL -o jmeter.tgz {JMETER_URL}"
               f" && echo '{JMETER_SHA512}  jmeter.tgz' | sha512sum -c - && tar -xzf jmeter.tgz && sleep infinity")
    spec = {"apiVersion": "v1", "kind": "Pod", "metadata": {"name": JMETER_POD},
            "spec": {"restartPolicy": "Always", "containers": [{
                "name": "jmeter", "image": JMETER_IMAGE, "workingDir": "/work", "command": ["sh", "-c", install],
                "resources": {"requests": {"cpu": "500m", "memory": "1Gi"}, "limits": {"memory": "2Gi"}}}]}}
    k.run("apply", "-f", "-", stdin=json.dumps(spec))
    k.run("wait", "--for=condition=Ready", f"pod/{JMETER_POD}", "--timeout=180s")
    for _ in range(90):
        if "jmeter" in k.run("exec", JMETER_POD, "--", "ls", "/opt/apache-jmeter-5.6.3/bin", check=False):
            return
        time.sleep(2)
    raise SystemExit("JMeter did not install in the pod")


def run_jmeter(k: Cluster, name: str, tok: str, users: int, seconds: int, rampup: int, out: Path) -> Path:
    k.run("exec", JMETER_POD, "--", "sh", "-c", f"rm -f /work/{name}.jtl /work/{name}.log")
    k.run("exec", JMETER_POD, "--", "/opt/apache-jmeter-5.6.3/bin/jmeter", "-n", "-t", "/work/plan.jmx",
          "-l", f"/work/{name}.jtl", "-j", f"/work/{name}.log", "-Jhost=ai-service", "-Jport=8007",
          f"-Jthreads={users}", f"-Jrampup={rampup}", f"-Jduration={seconds}", f"-Jtoken={tok}",
          "-Jtexts=/work/texts.txt", "-Jsample_variables=rt_ms")
    jtl = out / f"{name}.jtl"
    jtl.write_text(k.run("exec", JMETER_POD, "--", "cat", f"/work/{name}.jtl"))
    (out / f"{name}-jmeter.log").write_text(k.run("exec", JMETER_POD, "--", "cat", f"/work/{name}.log"))
    return jtl


def parser_stats(k: Cluster, since: str) -> dict:
    """Per message: how long the parser took (step log), and how many requests the rules answered."""
    js = (f"const s = ISODate('{since}');"
          "const t = db.ai_tasks.find({guest_id: '" + GUEST + "', created_datetime: {$gte: s}}, {warnings: 1, task_id: 1}).toArray();"
          "print(JSON.stringify({tasks: t.length,"
          " rules_used: t.filter(x => (x.warnings || []).some(w => /deterministic rules were used/.test(w))).length}))")
    return json.loads(k.mongo(js).strip() or "{}")


def restore_namespace(k: Cluster, original_image: str) -> None:
    k.set_env("agent-parser", PARSER_TIMEOUT_S=None, PARSER_DEADLINE_S=None, SEMANTIC_CACHE=None, SEMANTIC_MISS=None)
    k.run("set", "image", "deploy/agent-parser", f"agent-parser={original_image}")
    k.set_env("ai-watchdog", TASK_TIMEOUT_S=None)
    k.scale("ai-recorder", 1)
    k.scale("agent-parser", 1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--context", default="airbnb-prototype")
    ap.add_argument("--namespace", default="airbnb-bench")
    ap.add_argument("--before-image", required=True, help="backend image with the parser before the change")
    ap.add_argument("--after-image", required=True, help="backend image with the changed parser")
    ap.add_argument("--users", type=int, default=100)
    ap.add_argument("--seconds", type=int, default=300)
    ap.add_argument("--rampup", type=int, default=10)
    ap.add_argument("--only", help="comma separated config ids")
    a = ap.parse_args()
    if a.namespace == "airbnb":
        raise SystemExit("refusing the demo namespace")
    k, out = Cluster(a.context, a.namespace), Path(a.out).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    original = k.run("get", "deploy", "agent-parser", "-o", "jsonpath={.spec.template.spec.containers[0].image}")
    wanted = set(a.only.split(",")) if a.only else None
    texts = "\n".join(BASE + REWORDED) + "\n"
    (out / "request_texts.txt").write_text(texts)
    runner_pod(k)
    jmeter_pod(k)
    k.run("exec", "-i", JMETER_POD, "--", "sh", "-c", "cat > /work/plan.jmx", stdin=PLAN.read_text())
    k.run("exec", "-i", JMETER_POD, "--", "sh", "-c", "cat > /work/texts.txt", stdin=texts)
    k.set_env("ai-watchdog", TASK_TIMEOUT_S="900")
    k.run("rollout", "status", "deploy/ai-watchdog", "--timeout=300s")
    tok = token(k)
    warm_model(k)
    images = {"before": a.before_image, "after": a.after_image}
    warmed: dict[str, int] = {}
    summary = []
    try:
        for cid, label, cfg in CONFIGS:
            if wanted and cid not in wanted:
                continue
            print(f"== {cid} {label}", flush=True)
            image, snapshot = images[cfg["code"]], out / f"warm-cache-{cfg['code']}.json"
            if cfg["semantic"] and cfg["code"] not in warmed:
                warmed[cfg["code"]] = warm_cache(k, tok, image, snapshot)
                print(f"   warm-up ({cfg['code']}): {warmed[cfg['code']]} of {len(BASE)} parsed by the model", flush=True)
            apply(k, cfg, image)
            entries = restore_cache(k, snapshot) if cfg["semantic"] else None
            warm_model(k)
            started = datetime.now(UTC).isoformat(timespec="seconds")
            name = f"{cid}_{label}_{a.users}users"
            jtl = run_jmeter(k, name, tok, a.users, a.seconds, a.rampup, out)
            trips = out / f"{name}-roundtrips.jtl"
            round_trips(jtl, trips)
            if shutil.which("jmeter"):  # JMeter's HTML dashboard, built on this machine from the round trips
                shutil.rmtree(out / name, ignore_errors=True)
                subprocess.run(["jmeter", "-g", str(trips), "-o", str(out / name)], check=False,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            after = int(k.mongo("print(db.semantic_cache.countDocuments({}))").strip()) if cfg["semantic"] else None
            row = {"config": cid, "label": label, "parser_code": cfg["code"], "users": a.users, "parsers": cfg["parsers"],
                   "recorders": cfg["recorders"], "semantic_cache": cfg["semantic"], "miss_mode": cfg.get("miss") or "wait",
                   "started": started, **summarize(trips),
                   "cache_entries_at_start": entries, "model_answers_stored_in_window": after - entries if cfg["semantic"] else None,
                   **{f"tasks_{key}": value for key, value in parser_stats(k, started).items()}}
            summary.append(row)
            print("  ", row, flush=True)
    finally:
        restore_namespace(k, original)
    with (out / "ai_intake_summary.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    (out / "metadata.json").write_text(json.dumps({
        "when": datetime.now(UTC).isoformat(timespec="seconds"), "users": a.users, "seconds": a.seconds,
        "rampup_s": a.rampup, "namespace": a.namespace,
        "images": {code: image.rsplit("/", 1)[-1] for code, image in images.items()},
        "distinct_requests": len(BASE), "texts_in_rotation": len(BASE) + len(REWORDED), "warm_up_parsed": warmed,
        "workload": "POST /ai/requests, poll until parser stage ends", "load_generator": f"JMeter 5.6.3 in a pod ({JMETER_IMAGE})",
        "note": "every cached configuration starts from the same 8 warmed cache entries"}, indent=2))


if __name__ == "__main__":
    main()
