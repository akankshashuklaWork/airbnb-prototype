#!/usr/bin/env bash
# Runs ON THE EC2 BOX as root (deploy.sh calls it). Safe to re-run: the first run installs everything; later runs only
# rebuild and restart. It starts the app exactly as the README does locally (make up, make topics, make services-up), so
# what runs on AWS is what the tests and the demo ran.
set -euo pipefail

APP=/opt/airbnb-prototype
as_app() { sudo -u ubuntu -H bash -c "cd $APP && $*"; }   # sudo re-reads groups, so 'docker' membership applies at once

echo "== System packages"
if ! command -v docker >/dev/null || ! command -v node >/dev/null; then
  apt-get update -q
  apt-get install -yq docker.io docker-compose-v2 python3.12-venv make nginx curl ca-certificates openssl
  curl -fsSL https://deb.nodesource.com/setup_22.x | bash -   # Vite 8 needs Node >= 20.19; Ubuntu's own is 18
  apt-get install -yq nodejs
  usermod -aG docker ubuntu
fi

if ! swapon --show | grep -q swapfile; then   # headroom: Qwen (~6 GB) + Kafka + MySQL + Mongo + ~30 Python processes
  fallocate -l 4G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

echo "== Ollama + models"
command -v ollama >/dev/null || curl -fsSL https://ollama.com/install.sh | sh   # listens on 127.0.0.1:11434 only
for _ in $(seq 1 60); do curl -fsS -m 2 http://127.0.0.1:11434/api/version >/dev/null 2>&1 && break; sleep 1; done  # just installed: not up yet
ollama pull qwen3:8b
ollama pull nomic-embed-text

echo "== .env (generated once; MySQL keeps the passwords it was first started with, so never regenerate)"
if [ ! -f "$APP/.env" ]; then
  secret() { openssl rand -hex 24; }
  sed -e "s/^MYSQL_ROOT_PASSWORD=.*/MYSQL_ROOT_PASSWORD=$(secret)/" \
      -e "s/^USER_DB_PASSWORD=.*/USER_DB_PASSWORD=$(secret)/" \
      -e "s/^PROPERTY_DB_PASSWORD=.*/PROPERTY_DB_PASSWORD=$(secret)/" \
      -e "s/^BOOKING_DB_PASSWORD=.*/BOOKING_DB_PASSWORD=$(secret)/" \
      -e "s/^JWT_SECRET=.*/JWT_SECRET=$(secret)/" \
      -e "s/^# AI_REVIEWER_TOKEN=.*/AI_REVIEWER_TOKEN=$(secret)/" \
      "$APP/.env.example" > "$APP/.env"
  chown ubuntu:ubuntu "$APP/.env" && chmod 600 "$APP/.env"
fi

# The realtime gateway refuses WebSocket connections whose Origin it does not know (default: the Vite dev server only).
# The browser's origin here is this box's public address, so allow it. It changes after a stop/start: deploy again then.
TOKEN=$(curl -fsS -X PUT -H "X-aws-ec2-metadata-token-ttl-seconds: 60" http://169.254.169.254/latest/api/token)
PUBLIC_IP=$(curl -fsS -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/public-ipv4)
sed -i '/^ALLOWED_ORIGINS=/d' "$APP/.env" && echo "ALLOWED_ORIGINS=http://$PUBLIC_IP" >> "$APP/.env"

echo "== Python, databases, Kafka topics"
[ -x "$APP/.venv/bin/python" ] || as_app make venv
as_app ".venv/bin/python -m pip install -q -r requirements-dev.txt"   # picks up dependency changes on redeploy
as_app make up
as_app make topics

echo "== Frontend build"
as_app "cd frontend && npm ci --no-audit --no-fund && npm run build"

echo "== nginx"
cp "$APP/infrastructure/aws/nginx.conf" /etc/nginx/sites-available/airbnb-prototype
ln -sf /etc/nginx/sites-available/airbnb-prototype /etc/nginx/sites-enabled/airbnb-prototype
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl reload-or-restart nginx

echo "== Start on boot (so 'aws ec2 stop/start' brings the app back)"
cat > /etc/systemd/system/airbnb-prototype.service <<EOF
[Unit]
Description=Airbnb Prototype: databases, Kafka and services
After=docker.service ollama.service network-online.target
Requires=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
User=ubuntu
WorkingDirectory=$APP
ExecStart=/usr/bin/make up services-up
ExecStop=/usr/bin/make services-down
TimeoutStartSec=600

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable airbnb-prototype.service

echo "== Services (restart so new code is loaded)"
as_app make services-down || true
started=0; systemctl restart airbnb-prototype.service || started=1
journalctl -u airbnb-prototype.service -b -n 60 --no-pager -o cat   # 'up' prints each process: up / did NOT become healthy
[ "$started" -eq 0 ] || { echo "Some services failed: see /opt/airbnb-prototype/.run/<name>.log" >&2; exit 1; }
curl -fsS -o /dev/null -w "nginx -> frontend: HTTP %{http_code}\n" http://127.0.0.1/
echo "Deployed commit: $(cat "$APP/DEPLOYED_COMMIT" 2>/dev/null || echo unknown)"
