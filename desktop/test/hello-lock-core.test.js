// The app lock with Windows Hello (hello-lock-core.js): when StarkLLM locks, what unlocks it, and that the setting changes
// only with a yes of Windows Hello. The real Windows Hello window cannot be shown in a test: verify() is a stand-in.
const test = require('node:test');
const assert = require('node:assert/strict');
const { createLockState, normalSettings, helloResult, helloScript, MINUTES } = require('../hello-lock-core');

const MIN = 60 * 1000;
function clock() {
  const c = { at: 1000000 };
  c.now = () => c.at;
  return c;
}
const yes = async () => 'ok';
const no = async () => 'canceled';
const set = async () => 'available';

test('off by default: nothing locks, whatever happens', () => {
  const c = clock();
  const s = createLockState({ settings: undefined, now: c.now });
  assert.equal(s.isLocked(), false);
  s.away();
  c.at += 120 * MIN;
  assert.equal(s.tick(99999), false);
  assert.equal(s.back(), false);
  assert.equal(s.lockNow(), false);
  assert.deepEqual(s.settings(), { enabled: false, minutes: 5 });
});

test('settings: only 1, 5, 15 or 60 minutes; anything odd is 5 and off', () => {
  assert.deepEqual(MINUTES, [1, 5, 15, 60]);
  assert.deepEqual(normalSettings({ enabled: true, minutes: 15 }), { enabled: true, minutes: 15 });
  assert.deepEqual(normalSettings({ enabled: 'yes', minutes: 7 }), { enabled: false, minutes: 5 });
  assert.deepEqual(normalSettings(null), { enabled: false, minutes: 5 });
});

test('when on, StarkLLM starts locked and only a yes of Windows Hello unlocks it', async () => {
  const s = createLockState({ settings: { enabled: true, minutes: 5 } });
  assert.equal(s.isLocked(), true);
  assert.deepEqual(await s.unlock(no), { error: 'canceled' });
  assert.equal(s.isLocked(), true);
  assert.deepEqual(await s.unlock(async () => { throw new Error('PowerShell missing'); }), { error: 'failed' });
  assert.deepEqual(await s.unlock(async () => undefined), { error: 'failed' });
  assert.equal(s.isLocked(), true);
  assert.deepEqual(await s.unlock(yes), { ok: true });
  assert.equal(s.isLocked(), false);
});

test('one question at a time: a second unlock while Windows Hello is open does not ask again', async () => {
  const s = createLockState({ settings: { enabled: true } });
  let answer;
  let asked = 0;
  const first = s.unlock(() => { asked += 1; return new Promise((r) => { answer = r; }); });
  assert.equal(s.isAsking(), true);
  assert.deepEqual(await s.unlock(() => { asked += 1; return 'ok'; }), { error: 'busy' });
  answer('ok');
  assert.deepEqual(await first, { ok: true });
  assert.equal(asked, 1);
  assert.equal(s.isAsking(), false);
});

test('no use of the PC for the chosen minutes locks it; less does not', async () => {
  const c = clock();
  const s = createLockState({ settings: { enabled: true, minutes: 15 }, now: c.now });
  await s.unlock(yes);
  assert.equal(s.tick(15 * 60 - 1), false);
  assert.equal(s.isLocked(), false);
  assert.equal(s.tick(15 * 60), true);
  assert.equal(s.isLocked(), true);
  assert.equal(s.tick(99999), false, 'locked already: no second "locked now"');
});

test('away (minimised, closed to the tray, PC locked) for the minutes locks it when the user comes back, or on the next tick', async () => {
  const c = clock();
  const s = createLockState({ settings: { enabled: true, minutes: 1 }, now: c.now });
  await s.unlock(yes);
  s.away();
  c.at += 59 * 1000;
  assert.equal(s.back(), false, 'back within the minute');
  s.away();
  c.at += 30 * 1000;
  s.away(); // a second "away" (minimised, then the PC locked) keeps the first time
  c.at += 30 * 1000;
  assert.equal(s.back(), true);
  await s.unlock(yes);
  s.away();
  c.at += 2 * MIN;
  assert.equal(s.tick(0), true, 'the user is busy in other programs, StarkLLM is minimised: phones are refused from now on');
  await s.unlock(yes);
  assert.equal(s.back(), false, 'unlocking ends the time away');
});

test('turning the lock on needs Windows Hello set up and a yes; turning it off needs a yes too', async () => {
  const saved = [];
  const s = createLockState({ settings: {}, save: (x) => saved.push(x) });
  assert.deepEqual(await s.setEnabled(true, { available: async () => 'not-set-up', verify: yes }), { error: 'not-set-up' });
  assert.deepEqual(await s.setEnabled(true, { available: async () => 'failed', verify: yes }), { error: 'not-set-up' });
  assert.deepEqual(await s.setEnabled(true, { available: async () => 'blocked', verify: yes }), { error: 'blocked' });
  assert.deepEqual(await s.setEnabled(true, { available: set, verify: no }), { error: 'canceled' });
  assert.deepEqual(saved, [], 'nothing saved while it was not confirmed');
  assert.equal(s.settings().enabled, false);
  assert.deepEqual(await s.setEnabled(true, { available: set, verify: yes }), { ok: true, settings: { enabled: true, minutes: 5 } });
  assert.equal(s.isLocked(), false, 'turned on by the person at the PC: not locked now');
  assert.deepEqual(await s.setEnabled(false, { available: set, verify: no }), { error: 'canceled' });
  assert.equal(s.settings().enabled, true);
  assert.deepEqual(await s.setEnabled(false, { available: set, verify: yes }), { ok: true, settings: { enabled: false, minutes: 5 } });
  assert.deepEqual(saved, [{ enabled: true, minutes: 5 }, { enabled: false, minutes: 5 }]);
});

test('while locked, the page cannot change the lock or its minutes', async () => {
  const saved = [];
  const s = createLockState({ settings: { enabled: true, minutes: 5 }, save: (x) => saved.push(x) });
  assert.deepEqual(await s.setEnabled(false, { available: set, verify: yes }), { error: 'locked' });
  assert.deepEqual(s.setMinutes(60), { error: 'locked' });
  await s.unlock(yes);
  assert.deepEqual(s.setMinutes(7), { error: 'bad-minutes' });
  assert.deepEqual(s.setMinutes(60), { ok: true, settings: { enabled: true, minutes: 60 } });
  assert.deepEqual(saved, [{ enabled: true, minutes: 60 }]);
});

test('the answers of Windows Hello in our words; anything else is a failure', () => {
  assert.equal(helloResult('R:Verified\r\n'), 'ok');
  assert.equal(helloResult('R:Available\r\n'), 'available');
  assert.equal(helloResult('R:Canceled'), 'canceled');
  assert.equal(helloResult('R:NotConfiguredForUser'), 'not-set-up');
  assert.equal(helloResult('R:DeviceNotPresent'), 'not-set-up');
  assert.equal(helloResult('R:DisabledByPolicy'), 'blocked');
  assert.equal(helloResult('R:DeviceBusy'), 'busy');
  assert.equal(helloResult('R:RetriesExhausted'), 'too-many');
  assert.equal(helloResult('R:Something'), 'failed');
  assert.equal(helloResult('Verified'), 'failed', 'only the marked line counts');
  assert.equal(helloResult('warning\nR:Verified extra'), 'failed');
  assert.equal(helloResult(''), 'failed');
  assert.equal(helloResult(undefined), 'failed');
});

test('the helper asks Windows only; the text of the question comes from the environment, not the command', () => {
  const check = helloScript('check');
  const verify = helloScript('verify');
  assert.match(check, /CheckAvailabilityAsync/);
  assert.doesNotMatch(check, /RequestVerificationAsync/);
  assert.match(verify, /RequestVerificationAsync\(\[string\]\$env:STARKLLM_HELLO_MSG\)/);
  // eslint-disable-next-line no-control-regex
  assert.match(verify, /^[\x20-\x7e]+$/, 'plain ASCII on one line');
  assert.doesNotMatch(verify, /Invoke-Expression|iex |DownloadString|Net\.WebClient|Start-Process/);
});

test('Mac: only a Touch ID that is truly absent switches the lock off; blocked after wrong fingers, or not known, stays locked', async () => {
  const saved = [];
  let asked = 0;
  const cancel = async () => { asked += 1; return 'canceled'; };
  const fresh = () => createLockState({ settings: { enabled: true, minutes: 15, touchIdAtEnable: true }, save: (x) => saved.push(x) });
  const s = fresh();
  assert.deepEqual(s.settings(), { enabled: true, minutes: 15, touchIdAtEnable: true });
  assert.deepEqual(await s.unlock(cancel, { reach: async () => 'available' }), { error: 'canceled' });
  assert.equal(asked, 1);
  // too many wrong fingers (or anything not known): locked, Touch ID not asked, nothing saved
  for (const reach of [async () => 'locked-out', async () => 'something', async () => { throw new Error('bioutil missing'); }]) {
    assert.deepEqual(await s.unlock(cancel, { reach }), { error: 'locked-out' });
    assert.equal(s.isLocked(), true);
  }
  assert.equal(asked, 1);
  assert.deepEqual(saved, []);
  // truly absent: the lock switches itself off, StarkLLM opens
  let seen;
  const t = fresh();
  assert.deepEqual(await t.unlock(cancel, { reach: async (x) => { seen = x; return 'absent'; } }), { ok: true, switchedOff: true });
  assert.equal(seen.touchIdAtEnable, true, 'the check knows whether Touch ID was there when the lock was turned on');
  assert.equal(t.isLocked(), false);
  assert.deepEqual(t.settings(), { enabled: false, minutes: 15 });
  assert.equal(t.lockNow(), false, 'off: it does not lock again');
  assert.deepEqual(saved, [{ enabled: false, minutes: 15 }]);
  // Windows has no such way out: without reach a missing Windows Hello keeps StarkLLM locked
  const w = createLockState({ settings: { enabled: true } });
  assert.deepEqual(await w.unlock(async () => 'not-set-up'), { error: 'not-set-up' });
  assert.equal(w.isLocked(), true);
});

test('Mac: turning the lock on keeps that Touch ID was there; turning it off forgets it', async () => {
  const saved = [];
  const s = createLockState({ settings: {}, save: (x) => saved.push(x) });
  await s.setEnabled(true, { available: set, verify: yes, touchId: true });
  await s.setEnabled(false, { available: set, verify: yes });
  assert.deepEqual(saved, [{ enabled: true, minutes: 5, touchIdAtEnable: true }, { enabled: false, minutes: 5 }]);
  assert.deepEqual(normalSettings({ enabled: false, touchIdAtEnable: true }), { enabled: false, minutes: 5 });
  assert.deepEqual(normalSettings({ enabled: true, touchIdAtEnable: 'yes' }), { enabled: true, minutes: 5 });
});

test('Windows Hello removed, turned off by a policy or failing: locking the computer and signing in to Windows again opens StarkLLM', async () => {
  for (const why of ['not-set-up', 'blocked', 'failed']) {
    const c = clock();
    const s = createLockState({ settings: { enabled: true, minutes: 5 }, now: c.now });
    c.at += 1000;
    assert.deepEqual(await s.unlock(async () => why, { signIn: true }), { error: why, signIn: true });
    assert.equal(s.signedInAgain(), false, 'not without locking the computer first');
    c.at += 1000;
    s.screenLocked();
    assert.equal(s.signedInAgain(), true, why);
    assert.equal(s.isLocked(), false);
    assert.equal(s.settings().enabled, true, 'the lock stays on');
    assert.equal(s.lockNow(), true, 'and locks again as before');
    assert.equal(s.signedInAgain(), false, 'the way out was used: Windows Hello is asked again first');
  }
});

test('the way out by signing in never follows a cancelled or wrong try, too many tries, or a lock of the computer before', async () => {
  for (const why of ['canceled', 'too-many', 'busy']) {
    const c = clock();
    const s = createLockState({ settings: { enabled: true, minutes: 5 }, now: c.now });
    assert.deepEqual(await s.unlock(async () => why, { signIn: true }), { error: why });
    s.screenLocked();
    assert.equal(s.signedInAgain(), false, why);
    assert.equal(s.isLocked(), true);
  }
  const c = clock();
  const s = createLockState({ settings: { enabled: true, minutes: 5 }, now: c.now });
  s.screenLocked();
  c.at += 1000;
  await s.unlock(async () => 'not-set-up', { signIn: true });
  assert.equal(s.signedInAgain(), false, 'the computer was locked before Windows Hello failed');
  const mac = createLockState({ settings: { enabled: true, minutes: 5 }, now: c.now });
  assert.deepEqual(await mac.unlock(async () => 'failed'), { error: 'failed' }, 'only on Windows (signIn)');
  mac.screenLocked();
  assert.equal(mac.signedInAgain(), false);
});
