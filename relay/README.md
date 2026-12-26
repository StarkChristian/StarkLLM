# StarkLLM relay

The relay for phones away from home: it passes encrypted bytes between a paired phone and its PC (docs/phone-away.md).
`npm ci && node server.js`; settings and deployment are described in docs/phone-away.md.

- `./relay-direct off|on|status`: turns direct connections (phone and PC without the relay) off or on for every PC at
  once, without an app update. Off: PCs offer no direct way within 5 seconds and phones use the relay; nobody is
  disconnected. Uses `RELAY_DATA` like the service (else `~/starkllm-relay/data`).
- `deploy/`: the kit for a rented server in the EU (sandboxed systemd service, Caddy with no access log, a short
  journal) and its checklist (`deploy/README.md`); `deploy.test.js` checks it.
