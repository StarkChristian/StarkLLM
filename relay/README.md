# StarkLLM relay

The relay for phones away from home: it passes encrypted bytes between a paired phone and its PC (docs/phone-away.md).
`npm ci && node server.js`; settings and deployment are described in docs/phone-away.md.

- `./relay-direct off|on|status`: turns direct connections (phone and PC without the relay) off or on for every PC at
  once, without an app update. Off: PCs offer no direct way within 5 seconds and phones use the relay; nobody is
  disconnected. Uses `RELAY_DATA` like the service (else `~/starkllm-relay/data`).
- `deploy/`: the kit for a rented server in the EU (one install script; sandboxed systemd service, Caddy with no access
  log, firewall, health check, update with the way back, a short journal). The owner's steps: `deploy/OWNER-STEPS.md`;
  `deploy.test.js` checks the kit.
- `lab/nat/run.sh`: the NAT lab (simulated routers in Docker; five containers at once, so it runs as the GitHub workflow
  `nat-lab.yml`, started by hand); `lab/real/`: the kit for checks on real networks.
