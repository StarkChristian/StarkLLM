// 2.11: "Keep this computer awake while phones may connect from away" (keep-awake.js, phone-ipc.js, Settings > Phone).
// Off by default; while on, it holds 'prevent-app-suspension' only on mains power and only while a phone may connect
// from away, and lets go as soon as one of these ends.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { createKeepAwake, awayWanted, shouldHold } = require('../keep-awake');

function parts({ battery = false } = {}) {
  const calls = [];
  let next = 1; const started = new Set();
  const blocker = {
    start: (kind) => { calls.push(['start', kind]); const id = next++; started.add(id); return id; },
    stop: (id) => { calls.push(['stop', id]); started.delete(id); },
    isStarted: (id) => started.has(id),
  };
  const handlers = {};
  const power = { onBattery: battery, isOnBatteryPower() { return this.onBattery; }, on: (ev, f) => { handlers[ev] = f; } };
  const file = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'keep-awake-')), 'keep-awake.json');
  return { blocker, power, handlers, calls, started, file };
}
const AWAY = { enabled: true, away: true, devices: [{ id: 'a', away: true }, { id: 'b', away: false }] };

test('off by default: nothing is held, even with phones allowed away', () => {
  const p = parts();
  const k = createKeepAwake({ blocker: p.blocker, power: p.power, file: p.file, fs });
  assert.deepEqual(k.update(AWAY), { on: false, holding: false, onBattery: false });
  assert.deepEqual(p.calls, []);
});

test('on, mains power and a phone allowed away: held once; let go when away ends; the choice is kept', () => {
  const p = parts();
  const k = createKeepAwake({ blocker: p.blocker, power: p.power, file: p.file, fs });
  k.set(true);
  assert.equal(k.update(AWAY).holding, true);
  k.update(AWAY);
  assert.deepEqual(p.calls, [['start', 'prevent-app-suspension']], 'one hold, not one per change');
  assert.equal(k.update({ ...AWAY, away: false }).holding, false);
  assert.equal(p.started.size, 0);
  assert.equal(JSON.parse(fs.readFileSync(p.file, 'utf8')).on, true);
  const again = createKeepAwake({ blocker: p.blocker, power: p.power, file: p.file, fs });
  assert.equal(again.status().on, true, 'read back at the next start');
  k.set(false);
  assert.equal(JSON.parse(fs.readFileSync(p.file, 'utf8')).on, false);
});

test('on battery nothing is held; plugging in and out follows the power events', () => {
  const p = parts({ battery: true });
  const k = createKeepAwake({ blocker: p.blocker, power: p.power, file: p.file, fs });
  k.set(true);
  assert.equal(k.update(AWAY).holding, false);
  p.power.onBattery = false; p.handlers['on-ac']();
  assert.equal(k.status().holding, true);
  p.power.onBattery = true; p.handlers['on-battery']();
  assert.equal(k.status().holding, false);
  assert.equal(p.started.size, 0);
});

test('a phone may connect from away only with away mode on and a phone allowed away that has not expired', () => {
  assert.equal(awayWanted(AWAY), true);
  assert.equal(awayWanted({ ...AWAY, away: false }), false);
  assert.equal(awayWanted({ ...AWAY, enabled: false }), false);
  assert.equal(awayWanted({ ...AWAY, devices: [{ away: false }] }), false);
  assert.equal(awayWanted({ ...AWAY, devices: [{ away: true, expired: true }] }), false);
  assert.equal(awayWanted(null), false);
  assert.equal(shouldHold({ on: true, away: true, onBattery: false }), true);
  assert.equal(shouldHold({ on: true, away: true, onBattery: true }), false);
});

test('a broken file or blocker leaves the computer as it is', () => {
  const p = parts();
  fs.writeFileSync(p.file, '{not json');
  const k = createKeepAwake({ blocker: { start: () => { throw new Error('no'); }, stop() {}, isStarted: () => false }, power: null, file: p.file, fs });
  assert.equal(k.status().on, false);
  k.set(true);
  assert.equal(k.update(AWAY).holding, false);
});

test('the app wires it: Settings > Phone asks and sets it, every phone change and the start update it', () => {
  const main = fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf8');
  assert.match(main, /require\('\.\/keep-awake'\)\.createKeepAwake\(\{ blocker: require\('electron'\)\.powerSaveBlocker,/);
  assert.match(main, /keepAwake\(\)\.update\(phoneLink\.status\(\)\)/);
  assert.match(main, /phone\(\)\.start\(\)\.then\(\(\) => keepAwake\(\)\.update\(phone\(\)\.status\(\)\)\)/);
  assert.match(main, /registerPhoneSettings\(\{ ipcMain, allowed, phone, yes, notDone, keepAwake \}\)/);
  const handled = [];
  require('../phone-ipc').registerPhoneSettings({ ipcMain: { handle: (name) => handled.push(name) }, allowed: (f) => f, phone: () => ({}), yes: async () => true, notDone: () => ({}), keepAwake: () => ({}) });
  for (const name of ['phone:set-level', 'phone:set-away', 'phone:set-device-away', 'phone:set-direct', 'phone:set-port-map', 'phone:keep-awake', 'phone:set-keep-awake']) {
    assert.ok(handled.includes(name), name);
  }
  const preload = fs.readFileSync(path.join(__dirname, '..', 'preload.js'), 'utf8');
  assert.match(preload, /setKeepAwake: \(on\) => ipcRenderer\.invoke\('phone:set-keep-awake', Boolean\(on\)\)/);
});
