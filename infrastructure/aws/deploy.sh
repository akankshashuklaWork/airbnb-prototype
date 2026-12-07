#!/usr/bin/env bash
# Run on YOUR LAPTOP after launch.sh, and again after every change you want on the server.
# Ships the COMMITTED code of the current checkout (git archive HEAD), not uncommitted edits, so the server runs a commit
# you can name. The repository is private: copying over SSH means the server never holds a GitHub credential.
set -euo pipefail

STATE="$HOME/.airbnb-prototype-ec2.env"
[ -f "$STATE" ] || { echo "No $STATE: run infrastructure/aws/launch.sh first."; exit 1; }
set -a; . "$STATE"; set +a   # exports AWS_PROFILE so every aws call uses the account launch.sh used
cd "$(git rev-parse --show-toplevel)"

IP=$(aws --region "$REGION" ec2 describe-instances --instance-ids "$INSTANCE_ID" \
  --query 'Reservations[0].Instances[0].PublicIpAddress' --output text)   # changes after every stop/start
[ "$IP" != "None" ] || { echo "Instance has no public IP: is it stopped? aws ec2 start-instances --instance-ids $INSTANCE_ID"; exit 1; }

[ -z "$(git status --porcelain --untracked-files=no)" ] || echo "Note: uncommitted changes are NOT shipped."
echo "Shipping $(git rev-parse --short HEAD) to $IP..."

SSH=(ssh -i "$KEY_FILE" -o StrictHostKeyChecking=accept-new "ubuntu@$IP")
git archive --format=tar.gz HEAD | "${SSH[@]}" \
  'sudo mkdir -p /opt/airbnb-prototype && sudo tar xzf - -C /opt/airbnb-prototype && sudo chown -R ubuntu:ubuntu /opt/airbnb-prototype'
"${SSH[@]}" "echo $(git rev-parse HEAD) > /opt/airbnb-prototype/DEPLOYED_COMMIT && sudo bash /opt/airbnb-prototype/infrastructure/aws/setup-server.sh"

echo "Open http://$IP/   (SSH: ssh -i $KEY_FILE ubuntu@$IP)"
