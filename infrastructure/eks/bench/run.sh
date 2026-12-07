#!/usr/bin/env bash
# The JMeter AI intake run (B, B+S, B+S+K, B+S+K+Other) on EKS, with the settings of the 2026-12-07 run.
#
#   infrastructure/eks/bench/run.sh check            everything in place? (node, Ollama on it, models, images, data)
#   infrastructure/eks/bench/run.sh demo             new parser code, B+S only, 100 users, 120 s (about 4 minutes)
#   infrastructure/eks/bench/run.sh after            new parser code, all four configurations (about 30 minutes)
#   infrastructure/eks/bench/run.sh full             old and new code, all eight, exactly as on 2026-12-07 (about 80 minutes)
#   infrastructure/eks/bench/run.sh setup            recreate the namespace and the temporary node if they are gone
#   infrastructure/eks/bench/run.sh indexes          apply the demo database's MongoDB indexes to rental_benchmark
#
# Results go to ~/perf-results/<mode>-<time>/ (summary CSV, metadata, JMeter results, HTML dashboards).
set -euo pipefail

export AWS_PROFILE="${AWS_PROFILE:-airbnb-prototype}"
REGION=us-east-2 CLUSTER=airbnb-prototype NS=airbnb-bench
cd "$(git rev-parse --show-toplevel)"
REGISTRY="$(aws sts get-caller-identity --query Account --output text).dkr.ecr.$REGION.amazonaws.com"
BEFORE="$REGISTRY/airbnb-prototype/backend:1ec87e7"          # the parser before the change (and every other process)
AFTER="$REGISTRY/airbnb-prototype/backend:parser-49fedeb"    # feature/ai-parser-background-fill: thinking off, rules on a miss
PY="${PY:-.venv/bin/python}"
k() { kubectl --context "$CLUSTER" -n "$NS" "$@"; }

check() {
  local bad=0
  ok() { printf '  ok    %s\n' "$1"; }
  no() { printf '  MISSING %s\n' "$1"; bad=1; }
  echo "== Checking the benchmark setup"
  [ "$(aws eks describe-nodegroup --region $REGION --cluster-name $CLUSTER --nodegroup-name bench-ollama \
        --query 'nodegroup.scalingConfig.desiredSize' --output text 2>/dev/null)" = "1" ] \
    && ok "node group bench-ollama (c7i.4xlarge) at 1 node" || no "node group bench-ollama with 1 node (run.sh setup, or scale it to 1)"
  node=$(k get pod -l app=ollama -o jsonpath='{.items[0].spec.nodeName}' 2>/dev/null || true)
  [ -n "$node" ] && [ "$(kubectl --context $CLUSTER get node "$node" -o jsonpath='{.metadata.labels.role}')" = "bench-ollama" ] \
    && ok "Ollama runs on the 16-vCPU node" || no "Ollama on the bench-ollama node"
  models=$(k exec deploy/ollama -- ollama list 2>/dev/null || true)
  grep -q '^qwen3:8b' <<<"$models" && grep -q '^nomic-embed-text' <<<"$models" \
    && ok "models qwen3:8b and nomic-embed-text present" || no "models (k logs job/ollama-pull-models)"
  for tag in 1ec87e7 parser-49fedeb; do
    aws ecr describe-images --region $REGION --repository-name airbnb-prototype/backend --image-ids imageTag=$tag >/dev/null 2>&1 \
      && ok "ECR backend:$tag" || no "ECR backend:$tag"
  done
  n=$(k exec mysql-0 -- sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" -N property_db -e "SELECT COUNT(*) FROM properties WHERE host_id=\"host-perf\""' 2>/dev/null || echo 0)
  [ "${n:-0}" -ge 20000 ] && ok "$n perf listings in the benchmark MySQL" || no "20,000 perf listings (run.sh setup)"
  [ "$(k exec mongo-0 -- mongosh -quiet rental_benchmark --eval 'print(db.ai_tasks.getIndexes().some(i=>i.key.task_id))' 2>/dev/null)" = "true" ] \
    && ok "MongoDB indexes of the demo database in rental_benchmark" || no "MongoDB indexes (run.sh indexes)"
  [ "$(k get deploy -o jsonpath='{range .items[?(@.status.readyReplicas)]}{.metadata.name}{"\n"}{end}' | wc -l | tr -d ' ')" -ge 30 ] \
    && ok "deployments ready" || no "all deployments ready (k get deploy)"
  command -v jmeter >/dev/null && ok "jmeter on this machine (for the HTML dashboards)" || echo "  note  no local jmeter: no HTML dashboards"
  return $bad
}

run() {  # $1 = label, $2 = --only list (empty = all eight), $3 = seconds
  local out="$HOME/perf-results/$1-$(date -u +%Y%m%dT%H%M%SZ)"
  check || { echo "Fix the missing items first." >&2; exit 1; }
  echo "== Running ($1) -> $out"
  "$PY" -u tests/performance/ai_intake_compare_k8s.py --out "$out" --namespace "$NS" \
    --before-image "$BEFORE" --after-image "$AFTER" --users 100 --seconds "$3" ${2:+--only "$2"}
  echo "== Results: $out/ai_intake_summary.csv; dashboards: $out/<config>/index.html"
}

indexes() {  # the demo's MongoDB init (collections, validators, 49 indexes) applied to rental_benchmark; adds only
  k get configmap mongo-init -o jsonpath='{.data.001_init\.js}' | sed "s/'rental_mongo'/'rental_benchmark'/" \
    | k exec -i mongo-0 -- sh -c 'cat > /tmp/bench-init.js && mongosh -quiet /tmp/bench-init.js'
}

setup() {
  aws eks describe-nodegroup --region $REGION --cluster-name $CLUSTER --nodegroup-name bench-ollama >/dev/null 2>&1 \
    || eksctl create nodegroup -f infrastructure/eks/bench/nodegroup.yaml
  kubectl --context $CLUSTER create namespace $NS --dry-run=client -o yaml | kubectl --context $CLUSTER apply -f -
  if ! k get secret app-secrets >/dev/null 2>&1; then
    s() { openssl rand -hex 24; }
    k create secret generic app-secrets --from-literal=MYSQL_ROOT_PASSWORD="$(s)" --from-literal=USER_DB_PASSWORD="$(s)" \
      --from-literal=PROPERTY_DB_PASSWORD="$(s)" --from-literal=BOOKING_DB_PASSWORD="$(s)" \
      --from-literal=JWT_SECRET="$(s)" --from-literal=AI_REVIEWER_TOKEN="$(s)"
  fi
  "$PY" infrastructure/eks/bench/make_bench.py "$BEFORE" | kubectl --context $CLUSTER apply -f -
  k rollout status deployment --timeout=15m
  k wait --for=condition=complete job/ollama-pull-models --timeout=20m
  indexes
  # 20,000 perf listings, as in every JMeter run (idempotent: tops up to the count)
  k run seed-perf --rm -i --restart=Never --image="$BEFORE" --overrides='{"spec":{"containers":[{"name":"seed-perf",
    "image":"'"$BEFORE"'","stdin":true,"stdinOnce":true,"command":["python","-","--count","20000"],
    "envFrom":[{"configMapRef":{"name":"app-config"}},{"secretRef":{"name":"app-secrets"}}]}]}}' \
    < tests/performance/seed_properties.py
  check
}

case "${1:-}" in
  check) check ;;
  demo) run demo BSn 120 ;;
  after) run after Bn,BSn,BSKn,BSKOn 300 ;;
  full) run full "" 300 ;;
  setup) setup ;;
  indexes) indexes ;;
  *) sed -n '2,11p' "$0"; exit 2 ;;
esac
