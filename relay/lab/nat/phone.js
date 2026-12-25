// The phone of the NAT lab (run.sh), following the Android app (StarkApi.kt, Udp.kt; the steps are in ../phone-run.js):
// the first answer through the relay; then the direct way over UDP, else the relay at once. Prints one JSON line with
// the results.
'use strict';
const fs = require('fs');
const { createPhone } = require('../phone-run');

const [stunHost, stunPort] = process.env.LAB_STUN.split(':');
const phone = createPhone({
  pair: JSON.parse(fs.readFileSync('/out/pair.json', 'utf8')),
  relayUrl: process.env.LAB_RELAY,
  stun: [{ host: stunHost, port: Number(stunPort) }]
});

const out = { scenario: process.env.LAB_SCENARIO };   // also what was reached when something fails
phone.check(out).then(() => {
  phone.stop();
  console.log(`RESULT ${JSON.stringify(out)}`);
  process.exit(0);
}, (e) => { console.log(`RESULT ${JSON.stringify({ ...out, error: e.message })}`); process.exit(1); });
