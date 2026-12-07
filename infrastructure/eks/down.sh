#!/usr/bin/env bash
# DESTRUCTIVE: deletes the app (and all its data volumes), the EKS cluster, its VPC and node group, and the ECR images.
# Billing for this deployment stops once it finishes. The namespace goes first so Kubernetes removes the load balancer
# and EBS volumes it created; deleting only the cluster would leave them behind, still billed.
set -euo pipefail

export AWS_PROFILE="${AWS_PROFILE:-airbnb-prototype}"
REGION=us-east-2
CLUSTER=airbnb-prototype
cd "$(git rev-parse --show-toplevel)"

read -r -p "Delete cluster $CLUSTER, ALL its data and the ECR images? Type 'yes': " ok
[ "$ok" = yes ] || { echo "Cancelled."; exit 1; }

kubectl --context "$CLUSTER" delete namespace airbnb --ignore-not-found --wait=true --timeout=10m
eksctl delete cluster -f infrastructure/eks/cluster.yaml --wait
for part in backend frontend; do
  aws ecr delete-repository --region "$REGION" --repository-name "$CLUSTER/$part" --force >/dev/null 2>&1 || true
done
kubectl config delete-context "$CLUSTER" >/dev/null 2>&1 || true
echo "Done: cluster, volumes, load balancer and images deleted."
