// The phone of the NAT lab (run.sh), following the Android app (StarkApi.kt, Udp.kt; the steps are in ../phone-run.js):
// the first answer through the relay; then the direct way over UDP, else the relay at once. Prints one JSON line with
// the results, and fails when they are not what the scenario expects (so run.sh and the workflow nat-lab.yml fail).
'use strict';
const fs = require('fs');
const { createPhone } = require('../phone-run');

const [stunHost, stunPort] = process.env.LAB_STUN.split(':');
const phone = createPhone({
  pair: JSON.parse(fs.readFileSync('/out/pair.json', 'utf8')),
  relayUrl: process.env.LAB_RELAY,
  stun: [{ host: stunHost, port: Number(stunPort) }]
});

// what each scenario of run.sh must give
const expected = {
  cone: (o) => o.result === 'direct' && o.direct_2mb_ok && o.relay_2mb_ok,
  symmetric: (o) => o.result === 'relay' && o.relay_2mb_ok,
  off: (o) => o.offer === '409 direct-off' && o.result === 'relay' && o.hello_direct === false && o.relay_2mb_ok
};

const out = { scenario: process.env.LAB_SCENARIO };   // also what was reached when something fails
phone.check(out).then(() => {
  phone.stop();
  const ok = Boolean(expected[out.scenario] && expected[out.scenario](out) && out.first.via === 'relay');
  console.log(`RESULT ${JSON.stringify({ ...out, expected: ok })}`);
  process.exit(ok ? 0 : 1);
}, (e) => { console.log(`RESULT ${JSON.stringify({ ...out, error: e.message })}`); process.exit(1); });
