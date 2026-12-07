#!/usr/bin/env bash
# Run on YOUR LAPTOP. DESTRUCTIVE: terminates the instance (its disk and ALL demo data go with it), then deletes the
# security group and key pair that launch.sh made. Billing for this deployment stops once it finishes.
set -euo pipefail

STATE="$HOME/.airbnb-prototype-ec2.env"
[ -f "$STATE" ] || { echo "Nothing to tear down ($STATE not found)."; exit 0; }
set -a; . "$STATE"; set +a   # exports AWS_PROFILE so every aws call uses the account launch.sh used
aws() { command aws --region "$REGION" "$@"; }

read -r -p "Terminate $INSTANCE_ID in $REGION and delete all its data? Type 'yes': " ok
[ "$ok" = yes ] || { echo "Cancelled."; exit 1; }

aws ec2 terminate-instances --instance-ids "$INSTANCE_ID" >/dev/null
aws ec2 wait instance-terminated --instance-ids "$INSTANCE_ID"
aws ec2 delete-security-group --group-id "$SG_ID"
aws ec2 delete-key-pair --key-name "$KEY_NAME"
rm -f "$KEY_FILE" "$STATE"
echo "Done: instance, security group and key pair deleted."
