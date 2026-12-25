// The phone side of the kit for real networks (README.md here). Run it on a laptop on another network (mobile data,
// another Wi-Fi) with a pairing file that pc.js wrote on the test PC:
//
//   node phone.js phone-1.json check               the whole way once: relay, then direct over UDP (jobs 1 and 2)
//   node phone.js phone-1.json watch [--seconds 300]  one hello through the relay each second (jobs 4 and 5)
//
// It prints JSON lines without keys, tokens or addresses, so they can be sent back as they are.
'use strict';
const fs = require('fs');
const { createPhone } = require('../phone-run');
const { DEFAULT_STUN } = require('../../../desktop/udp-direct');
const { parseArgs, parseStun, scrub } = require('./args');

const say = (obj) => console.log(JSON.stringify({ t: new Date().toISOString().slice(11, 19), ...obj }));

// what changed between two ticks, in words; null when nothing did
function change(before, now) {
  const word = (x) => (x.refused ? `refused by the ${x.refused === 'pc' ? 'PC' : 'relay'} (${x.status})` : x.via ? `answers via ${x.via}${x.direct_offered === false ? ', no direct way offered' : ''}` : 'no answer');
  return !before || word(before) !== word(now) ? word(now) : null;
}

async function main(argv, { udp = {}, tickMs = 1000 } = {}) {
  const opts = parseArgs(argv);
  const [file, mode = 'check'] = opts._;
  if (!file || !['check', 'watch'].includes(mode)) throw new Error('usage: node phone.js <pairing file> check|watch [--seconds 300]');
  const saved = JSON.parse(fs.readFileSync(file, 'utf8'));
  const stun = opts.stun || saved.stun ? parseStun(opts.stun || saved.stun) : DEFAULT_STUN;
  const phone = createPhone({ pair: saved, relayUrl: saved.relay, stun, udp });
  try {
    if (mode === 'check') {
      const out = {};
      try { await phone.check(out); } catch (e) { out.error = scrub(e.message); }
      say({ result: out });
      return out.error ? 1 : 0;
    }
    const seconds = Number(opts.seconds || 300);
    const end = Date.now() + seconds * 1000;
    let before = null;
    const counts = { answered: 0, refused: 0, failed: 0 };
    while (Date.now() < end) {
      const started = Date.now();
      const now = await phone.tick();
      counts[now.via ? 'answered' : now.refused ? 'refused' : 'failed'] += 1;
      const what = change(before, now);
      if (what) say({ change: what, ms: now.ms, ...(now.error && !now.refused ? { error: scrub(now.error) } : {}) });
      before = now;
      await new Promise((r) => setTimeout(r, Math.max(0, tickMs - (Date.now() - started))));
    }
    say({ summary: counts });
    return 0;
  } finally {
    phone.stop();
  }
}

if (require.main === module) main(process.argv.slice(2)).then((code) => process.exit(code), (e) => { console.error(e.message); process.exit(2); });
module.exports = { main, change };
