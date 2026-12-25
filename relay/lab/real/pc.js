// The PC side of the kit for real networks (README.md here; the job list is docs/design/phone-anywhere.md 5.5). Run it
// on the test PC instead of StarkLLM: the real phone link and relay client in front of a stand-in for the engine, so
// nothing of the user is involved. It pairs phone stand-ins on its own loopback and writes one file per phone for
// phone.js, which runs on another network.
//
//   node pc.js --relay wss://relay.example.org [--phones 2] [--out folder] [--stun host:port]
//
// Then, typed here: status | remove <n> | away <n> off|on | quit. Every line it prints is free of keys, tokens and
// addresses, so it can be sent back as it is. The pairing files are secrets of this run; quit deletes them.
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const readline = require('readline');
const { startPc } = require('../pc-run');
const { parseArgs, parseStun } = require('./args');

const say = (line) => console.log(`${new Date().toISOString().slice(11, 19)} ${line}`);

async function main(argv) {
  const opts = parseArgs(argv);
  if (!/^wss?:\/\/[^/]+$/.test(opts.relay || '')) throw new Error('usage: node pc.js --relay wss://host [--phones 2] [--out folder] [--stun host:port]');
  const count = Number(opts.phones || 1);
  if (!Number.isInteger(count) || count < 1 || count > 4) throw new Error('--phones: 1 to 4');
  const out = path.resolve(opts.out || '.');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-kit-'));
  const names = Array.from({ length: count }, (_, i) => `phone-${i + 1}`);
  // the phone link's own log stays out: it may name addresses; the status lines say what the job list needs
  const pc = await startPc({ dir, relayUrl: opts.relay, stun: opts.stun ? parseStun(opts.stun) : null, phones: names });
  const files = pc.phones.map((p) => {
    const file = path.join(out, `${p.name}.json`);
    fs.writeFileSync(file, JSON.stringify({ relay: opts.relay, ...(opts.stun ? { stun: opts.stun } : {}), ...p.pair }), { mode: 0o600 });
    return file;
  });
  let last = '';
  const status = (always = true) => {
    const now = JSON.stringify(pc.status());
    if (always || now !== last) say(`status ${now}`);
    last = now;
  };
  let done = false;
  const quit = () => {
    if (done) return;
    done = true;
    pc.stop();
    for (const f of files) fs.rmSync(f, { force: true });
    fs.rmSync(dir, { recursive: true, force: true });
    say('stopped; pairing files deleted');
    setTimeout(() => process.exit(0), 200);
  };
  say(`READY ${files.map((f) => path.basename(f)).join(' ')} in ${out}`);
  status();
  const timer = setInterval(() => status(false), 1000);   // a line whenever something changes
  timer.unref();
  process.on('SIGINT', quit);
  process.on('SIGTERM', quit);
  readline.createInterface({ input: process.stdin }).on('line', (line) => {
    const [cmd, n, onOff] = line.trim().split(/\s+/);
    try {
      if (cmd === 'status') status();
      else if (cmd === 'quit') quit();
      else if (cmd === 'remove') { pc.remove(`phone-${n}`); say(`removed phone-${n}`); status(); }
      else if (cmd === 'away' && ['on', 'off'].includes(onOff)) { pc.deviceAway(`phone-${n}`, onOff === 'on'); say(`phone-${n} away ${onOff}`); }
      else if (cmd) say('commands: status | remove <n> | away <n> off|on | quit');
    } catch (e) { say(`error: ${e.message}`); }
  });
}

if (require.main === module) main(process.argv.slice(2)).catch((e) => { console.error(e.message); process.exit(2); });
module.exports = { main };
