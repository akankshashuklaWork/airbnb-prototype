#!/usr/bin/env bash
# Build the two images, push them to ECR, and roll them out on the EKS cluster (create it first: eksctl create cluster -f infrastructure/eks/cluster.yaml).
# Run from your laptop again after every change. Ships the COMMITTED code: the image tag is the commit id.
#
#   infrastructure/eks/deploy.sh                      website open to your current IP only (default)
#   WEB_CIDR=0.0.0.0/0 infrastructure/eks/deploy.sh   website open to everyone (e.g. for the grader)
set -euo pipefail

export AWS_PROFILE="${AWS_PROFILE:-airbnb-prototype}"
REGION=us-east-2
CLUSTER=airbnb-prototype
cd "$(git rev-parse --show-toplevel)"

ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
REGISTRY="$ACCOUNT.dkr.ecr.$REGION.amazonaws.com"
TAG=$(git rev-parse --short HEAD)
[ -z "$(git status --porcelain --untracked-files=no)" ] || echo "Note: uncommitted changes are NOT in the images."

# Always name the context: kubectl's current context may point at some other cluster.
aws eks update-kubeconfig --region "$REGION" --name "$CLUSTER" --alias "$CLUSTER" >/dev/null
k() { kubectl --context "$CLUSTER" -n airbnb "$@"; }

echo "== Images -> ECR ($TAG)"
aws ecr get-login-password --region "$REGION" | docker login --username AWS --password-stdin "$REGISTRY" >/dev/null
for part in backend frontend; do
  repo="$CLUSTER/$part"
  aws ecr describe-repositories --region "$REGION" --repository-names "$repo" >/dev/null 2>&1 ||
    aws ecr create-repository --region "$REGION" --repository-name "$repo" \
      --image-scanning-configuration scanOnPush=true >/dev/null
  # EKS nodes are x86 (t3); building on an Apple-silicon Mac needs the explicit platform.
  docker buildx build --platform linux/amd64 -f "infrastructure/eks/Dockerfile.$part" -t "$REGISTRY/$repo:$TAG" --push .
done

echo "== Namespace, secrets, database init scripts"
kubectl --context "$CLUSTER" create namespace airbnb --dry-run=client -o yaml | kubectl --context "$CLUSTER" apply -f -
if ! k get secret app-secrets >/dev/null 2>&1; then   # generated once: MySQL keeps the passwords it was first started with
  secret() { openssl rand -hex 24; }
  k create secret generic app-secrets \
    --from-literal=MYSQL_ROOT_PASSWORD="$(secret)" --from-literal=USER_DB_PASSWORD="$(secret)" \
    --from-literal=PROPERTY_DB_PASSWORD="$(secret)" --from-literal=BOOKING_DB_PASSWORD="$(secret)" \
    --from-literal=JWT_SECRET="$(secret)" --from-literal=AI_REVIEWER_TOKEN="$(secret)"
fi
# Same files and order as docker-compose.yml mounts them, so the schema has one source.
k create configmap mysql-init --dry-run=client -o yaml \
  --from-file=10_user_db.sql=databases/mysql/user_db/V001__init.sql \
  --from-file=20_property_db.sql=databases/mysql/property_db/V001__init.sql \
  --from-file=30_booking_db.sql=databases/mysql/booking_db/V001__init.sql \
  --from-file=35_booking_db_waitlist.sql=databases/mysql/booking_db/V002__waitlist_offer_lifecycle.sql \
  --from-file=99_create_users.sh=databases/mysql/99_create_users.sh | k apply -f -
k create configmap mongo-init --dry-run=client -o yaml --from-file=001_init.js=databases/mongodb/001_init.js | k apply -f -

echo "== Infrastructure (Kafka, MySQL, MongoDB, Redis, Ollama)"
k delete job ollama-pull-models --ignore-not-found >/dev/null   # a Job cannot change: recreate (a no-op pull once the models are there)
kubectl --context "$CLUSTER" apply -f infrastructure/eks/k8s/infra.yaml

echo "== Application ($TAG)"
WEB_CIDR="${WEB_CIDR:-$(curl -fsS https://checkip.amazonaws.com | tr -d '[:space:]')/32}"
k delete job create-topics --ignore-not-found >/dev/null   # a Job's pod template cannot change: recreate it
python3 infrastructure/eks/render_apps.py --backend "$REGISTRY/$CLUSTER/backend:$TAG" \
  --frontend "$REGISTRY/$CLUSTER/frontend:$TAG" --web-cidr "$WEB_CIDR" | k apply -f -

echo "== Load balancer"
HOST=""
for _ in $(seq 1 60); do
  HOST=$(k get service frontend -o jsonpath='{.status.loadBalancer.ingress[0].hostname}')
  [ -n "$HOST" ] && break; sleep 5
done
[ -n "$HOST" ] || { echo "The load balancer has no address yet: k get service frontend" >&2; exit 1; }
if [ "$(k get configmap app-config -o jsonpath='{.data.ALLOWED_ORIGINS}')" != "http://$HOST" ]; then
  k patch configmap app-config --type merge -p "{\"data\":{\"ALLOWED_ORIGINS\":\"http://$HOST\"}}"
  k rollout restart deployment/realtime-gateway   # env is read at start: restart to pick the new origin up
fi

echo "== Waiting for rollouts (the first deploy also downloads the ~5 GB model)"
k rollout status deployment --timeout=15m || true
k get pods -o wide
echo "Website (open to $WEB_CIDR; DNS can take a few minutes): http://$HOST/"
