#!/usr/bin/env bash
# Run on YOUR LAPTOP (needs the AWS CLI, signed in: `aws login`). Creates, once:
#   a key pair (private key saved to ~/.ssh/airbnb-prototype-ec2.pem), a security group, and one t3.xlarge Ubuntu 24.04
#   instance with a 60 GB disk. Writes what it made to ~/.airbnb-prototype-ec2.env (outside the repo) for deploy.sh/teardown.sh.
#
#   infrastructure/aws/launch.sh                         SSH and the website open to your current IP only (default)
#   WEB_CIDR=0.0.0.0/0 infrastructure/aws/launch.sh      website open to everyone (e.g. for the grader); SSH stays yours
#   AWS_PROFILE=name infrastructure/aws/launch.sh        use a named CLI profile; deploy.sh and teardown.sh reuse it
#
# Cost: t3.xlarge is about $0.17/hour while running plus about $5/month for the disk. Stop or tear down when idle.
set -euo pipefail

REGION="${AWS_REGION:-us-west-2}"
NAME=airbnb-prototype
KEY_FILE="$HOME/.ssh/$NAME-ec2.pem"
STATE="$HOME/.$NAME-ec2.env"
aws() { command aws --region "$REGION" "$@"; }

if [ -f "$STATE" ]; then echo "Already launched (see $STATE). Run teardown.sh first to start over."; exit 1; fi
aws sts get-caller-identity >/dev/null || { echo "Not signed in to AWS: run 'aws login' first."; exit 1; }

MY_IP="$(curl -fsS https://checkip.amazonaws.com | tr -d '[:space:]')/32"
WEB_CIDR="${WEB_CIDR:-$MY_IP}"

echo "Key pair..."
mkdir -p "$HOME/.ssh"
aws ec2 create-key-pair --key-name "$NAME" --query KeyMaterial --output text > "$KEY_FILE"
chmod 400 "$KEY_FILE"

echo "Security group (SSH from $MY_IP, web from $WEB_CIDR)..."
VPC_ID=$(aws ec2 describe-vpcs --filters Name=isDefault,Values=true --query 'Vpcs[0].VpcId' --output text)
SG_ID=$(aws ec2 create-security-group --group-name "$NAME" --description "$NAME demo box" --vpc-id "$VPC_ID" \
  --query GroupId --output text)
aws ec2 authorize-security-group-ingress --group-id "$SG_ID" --protocol tcp --port 22 --cidr "$MY_IP" >/dev/null
aws ec2 authorize-security-group-ingress --group-id "$SG_ID" --protocol tcp --port 80 --cidr "$WEB_CIDR" >/dev/null
# Nothing else is opened: MySQL, MongoDB, Redis, Kafka and the service ports stay unreachable from the internet.

AMI=$(aws ssm get-parameter --name /aws/service/canonical/ubuntu/server/24.04/stable/current/amd64/hvm/ebs-gp3/ami-id \
  --query Parameter.Value --output text)

echo "Instance (t3.xlarge, $AMI)..."
INSTANCE_ID=$(aws ec2 run-instances --image-id "$AMI" --instance-type t3.xlarge --key-name "$NAME" \
  --security-group-ids "$SG_ID" \
  --block-device-mappings 'DeviceName=/dev/sda1,Ebs={VolumeSize=60,VolumeType=gp3,DeleteOnTermination=true}' \
  --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=$NAME}]" \
  --query 'Instances[0].InstanceId' --output text)

cat > "$STATE" <<EOF
REGION=$REGION
AWS_PROFILE=${AWS_PROFILE:-default}
INSTANCE_ID=$INSTANCE_ID
SG_ID=$SG_ID
KEY_NAME=$NAME
KEY_FILE=$KEY_FILE
EOF

aws ec2 wait instance-running --instance-ids "$INSTANCE_ID"
IP=$(aws ec2 describe-instances --instance-ids "$INSTANCE_ID" --query 'Reservations[0].Instances[0].PublicIpAddress' --output text)
echo "Running: $INSTANCE_ID at $IP. Next: infrastructure/aws/deploy.sh"
