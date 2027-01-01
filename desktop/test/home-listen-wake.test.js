// The phone link on the home network after sleep: Windows may call the network Public for a moment while it
// identifies it again, and the 30-second timer may not run again. Waking up and a change of the adapters make the
// home listener check again at once and shortly after, so it listens again (home-listen.js).
const test = require('node:test');
const assert = require('node:assert/strict');
const { EventEmitter } = require('events');
const { createHomeListeners } = require('../home-listen');

const HOME = { Ethernet: [{ family: 'IPv4', address: '192.168.1.20', internal: false }] };
const flush = async () => { for (let i = 0; i < 10; i += 1) await new Promise((r) => setImmediate(r)); };

// timers the test runs by hand; "asleep" stops the interval for good, as after a sleep in which it was lost
function handTimers() {
  const intervals = new Set();
  const timeouts = new Set();
  return {
    intervals, timeouts,
    setInterval: (fn) => { const x = { fn }; intervals.add(x); return x; },
    clearInterval: (x) => intervals.delete(x),
    setTimeout: (fn, ms) => { const x = { fn, ms }; timeouts.add(x); return x; },
    clearTimeout: (x) => timeouts.delete(x),
    tickAll() { for (const x of Array.from(intervals)) x.fn(); },   // a copy: a tick may set the interval anew
    runTimeouts() { const due = [...timeouts]; timeouts.clear(); for (const x of due) x.fn(); },
  };
}

function setUp(t, { ifs = HOME } = {}) {
  const state = { reads: [], ifs };
  const logs = [];
  const power = new EventEmitter();
  const timers = handTimers();
  const createServer = () => { const s = new EventEmitter(); s.listen = (p, h, cb) => setImmediate(cb); s.close = () => {}; return s; };
  const home = createHomeListeners({
    interfaces: () => state.ifs,
    publicNets: async () => (state.reads.length ? state.reads.shift() : state.profile),
    log: (m) => logs.push(m), createServer, power: () => power, timers, syncMs: 30000, watchMs: 5000,
  });
  t.after(() => home.stop());
  return { home, state, logs, power, timers };
}

test('after waking up with a stale Public reading, the home listener listens again', async (t) => {
  const { home, state, logs, power, timers } = setUp(t);
  state.profile = new Set();                                   // Private
  await home.start({ emit() {} }, 47615, new Set());
  assert.deepEqual(home.addresses(), ['192.168.1.20']);

  // the first check after sleep reads Public while Windows identifies the network; then the timer is gone
  state.profile = new Set(['Ethernet']);
  await home.sync();
  assert.deepEqual(home.addresses(), []);
  state.profile = new Set();                                   // Windows settles on Private
  timers.intervals.clear();                                    // the 30-second timer does not run again

  state.reads.push(new Set(['Ethernet']));                     // right at waking up: still the stale Public reading
  power.emit('resume');
  await flush();
  assert.deepEqual(home.addresses(), []);
  timers.runTimeouts();                                        // a few seconds later
  await flush();
  assert.deepEqual(home.addresses(), ['192.168.1.20']);
  assert.equal(timers.intervals.size, 1);                      // and the timer is set anew

  assert.ok(logs.includes('phone link: the computer woke up; checking the home network again'));
  assert.ok(logs.includes('phone link: networks Windows marks as Public: Ethernet'));
  assert.ok(logs.includes('phone link: networks Windows marks as Public: none'));
  assert.equal(logs.filter((l) => l === 'phone link: listening on the home network at 192.168.1.20').length, 2);
});

test('a change of the network adapters is checked at the next look, not after 30 seconds', async (t) => {
  const { home, state, logs, timers } = setUp(t, { ifs: {} });  // asleep: no address yet
  state.profile = new Set();
  await home.start({ emit() {} }, 47615, new Set());
  assert.deepEqual(home.addresses(), []);
  state.ifs = HOME;                                            // the adapter is back
  timers.tickAll();                                            // one look (5 s), long before the full check
  await flush();
  assert.deepEqual(home.addresses(), ['192.168.1.20']);
  assert.ok(logs.includes('phone link: the network adapters changed; checking again'));
});

test('stopping ends the power events, the timer and the checks still due', async (t) => {
  const { home, state, power, timers } = setUp(t);
  state.profile = new Set();
  await home.start({ emit() {} }, 47615, new Set());
  power.emit('resume');
  await flush();
  home.stop();
  assert.equal(power.listenerCount('resume'), 0);
  assert.equal(timers.intervals.size, 0);
  assert.equal(timers.timeouts.size, 0);
  assert.deepEqual(home.addresses(), []);
});
