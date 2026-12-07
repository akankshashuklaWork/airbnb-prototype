# Deploying to AWS (one EC2 instance)

The whole platform runs on one Ubuntu 24.04 `t3.xlarge` (4 vCPU, 16 GB) exactly as it runs on a laptop: MySQL, MongoDB,
Redis and Kafka in Docker (`make up`), the services and workers as processes (`make services-up`), local Qwen through
Ollama, and nginx in front serving the built frontend. Scripts are in `infrastructure/aws/`.

## Steps (from your laptop, in the repo)

1. Sign in to AWS: `aws login` (or `aws login --profile <name>` and then `export AWS_PROFILE=<name>` to use a separate
   profile; `launch.sh` records it and the other scripts reuse it). Region defaults to `us-west-2`; set `AWS_REGION` to change it.
2. `infrastructure/aws/launch.sh` creates a key pair (`~/.ssh/airbnb-prototype-ec2.pem`), a security group and the
   instance. By default the website and SSH are open **to your IP only**. To let others (e.g. the grader) open the site,
   launch with `WEB_CIDR=0.0.0.0/0 infrastructure/aws/launch.sh`.
3. `infrastructure/aws/deploy.sh` copies the committed code and runs `setup-server.sh` on the box. The first run takes
   15–25 minutes (packages, the ~5 GB Qwen model, Python and npm dependencies). It ends by printing `http://<ip>/`.
4. Optional demo data: `ssh -i ~/.ssh/airbnb-prototype-ec2.pem ubuntu@<ip>`, then
   `cd /opt/airbnb-prototype && make seed-demo CREDS=~/demo-creds.json`.

To ship a new commit: check it out locally and run `deploy.sh` again. Data and generated secrets are kept.

## Cost and switching off

| State | Cost (us-west-2, approx.) | How |
|---|---|---|
| Running | ~$0.17/hour (~$4/day) + disk | — |
| Stopped | ~$5/month for the 60 GB disk | `aws ec2 stop-instances --instance-ids <id>`; `start-instances` brings the app back by itself (systemd unit). The public IP changes; `deploy.sh` looks it up |
| Torn down | $0 | `infrastructure/aws/teardown.sh` — **deletes all data** |

The instance id is in `~/.airbnb-prototype-ec2.env`.

## What is and is not exposed

Only ports 22 (your IP) and 80 are open. MySQL, MongoDB, Redis, Kafka, Ollama and the service ports (8001–8008) are
reachable only from the instance itself. Database passwords, `JWT_SECRET` and `AI_REVIEWER_TOKEN` are generated on the
box on first deploy into `/opt/airbnb-prototype/.env` (mode 600) and never leave it.

**Limits, stated plainly:** plain HTTP (no domain, no TLS), so passwords cross the network unencrypted. That is why the
default is your IP only. One instance means no redundancy: if it dies, the demo is down. Qwen runs on CPU, so AI debate
explanations take noticeably longer than on a laptop with a GPU.

## Why this design (defend it)

- **One box that runs the README commands.** What runs on AWS is what the tests and the section 11 demo ran, with no
  second way of starting the system to keep correct. The deliverable (R-2.B) asks for deployment instructions; this
  makes them executable.
- **nginx mirrors `vite.config.ts`.** The services do not enable CORS, so the browser must see one origin; nginx does in
  production what the Vite proxy does in development. If a slice adds a path to one, add it to the other.
- **Code is copied with `git archive` over SSH,** not cloned: the repo is private, and this way the server holds no
  GitHub credential. `DEPLOYED_COMMIT` on the box records exactly which commit is live.
- **Rejected:** ECS Fargate + RDS + DocumentDB + ElastiCache + MSK. Production-like, but it needs Dockerfiles for ~30
  processes and costs hundreds of dollars a month; not required by the brief (ADR-002 already defers managed Kafka).
  Also rejected: a GPU instance for Qwen (several times the price for faster explanations only; scoring is deterministic).
