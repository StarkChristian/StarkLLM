// The PC of the NAT lab (run.sh): the real phone link with the relay client and the direct ways, in front of a stand-in
// for the engine (../pc-run.js). It pairs one phone on its own loopback and writes what the phone app would have scanned
// to /out/pair.json.
'use strict';
const fs = require('fs');
const { startPc } = require('../pc-run');

const [host, port] = process.env.LAB_STUN.split(':');   // 11.11.0.10:3478
(async () => {
  const pc = await startPc({
    dir: '/tmp/pc', relayUrl: process.env.LAB_RELAY, stun: [{ host, port: Number(port) }],
    link: { interfaces: () => ({ eth0: [{ family: 'IPv4', address: '10.31.1.10', internal: false }] }), firstPort: 47615, listenHost: '0.0.0.0' },
    log: (l) => console.log(new Date().toISOString(), l)
  });
  const s = pc.status();
  console.log('relay', s.relay, 'udp', s.udp);
  fs.writeFileSync('/out/pair.json.tmp', JSON.stringify(pc.phones[0].pair));
  fs.renameSync('/out/pair.json.tmp', '/out/pair.json');
})().catch((e) => { console.error(e); process.exit(1); });
