# The lab's one image: Node for the PC, the phone and the relay, iptables and iproute2 for the two NAT routers.
# The repository is mounted read-only at /repo (run.sh); nothing of StarkLLM is copied into the image.
FROM node:22-bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends iptables iproute2 conntrack && rm -rf /var/lib/apt/lists/*
