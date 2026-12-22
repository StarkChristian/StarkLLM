// Quitting never waits long (quit-guard.js): a step before the end that never answers (an open Keychain question) does
// not keep the app alive; a kill from the system or a script ends it the same way.
const test = require('node:test');
const assert = require('node:assert/strict');
const { EventEmitter } = require('events');
const { guardQuit, LIMIT_MS } = require('../quit-guard');

function fakeApp() {
  const app = new EventEmitter();
  app.exits = [];
  app.quits = 0;
  app.exit = (code) => app.exits.push(code);
  app.quit = () => { app.quits += 1; app.emit('before-quit', { preventDefault() {} }); };
  return app;
}

function fakeTimer() {
  const pending = [];
  const timer = (fn, ms) => { pending.push({ fn, ms }); return pending.length; };
  return { timer, pending, fire: () => pending.splice(0).forEach((t) => t.fn()) };
}

test('the limit is about 2 seconds', () => {
  assert.ok(LIMIT_MS >= 1000 && LIMIT_MS <= 2500);
});

test('a quit that another handler holds up ends after the limit, the engine first', () => {
  const app = fakeApp();
  const t = fakeTimer();
  const order = [];
  app.exit = (code) => order.push(`exit ${code}`);
  guardQuit(app, { timer: t.timer, beforeExit: () => order.push('engine stops'), proc: new EventEmitter() });
  app.on('before-quit', (event) => event.preventDefault()); // waits for an answer that never comes
  app.emit('before-quit', { preventDefault() {} });
  assert.equal(t.pending.length, 1);
  assert.equal(t.pending[0].ms, LIMIT_MS);
  t.fire();
  assert.deepEqual(order, ['engine stops', 'exit 0']);
});

test('one limit for the whole quit, even when quit is asked again', () => {
  const app = fakeApp();
  const t = fakeTimer();
  guardQuit(app, { timer: t.timer, proc: new EventEmitter() });
  app.emit('before-quit', {});
  app.emit('before-quit', {});
  assert.equal(t.pending.length, 1);
});

test('SIGTERM and SIGINT quit the app with the same limit', () => {
  for (const signal of ['SIGTERM', 'SIGINT']) {
    const app = fakeApp();
    const t = fakeTimer();
    const proc = new EventEmitter();
    guardQuit(app, { timer: t.timer, proc });
    proc.emit(signal);
    assert.equal(app.quits, 1);
    assert.equal(t.pending.length, 1);
    t.fire();
    assert.deepEqual(app.exits, [0]);
  }
});

test('an error of the last step does not stop the end', () => {
  const app = fakeApp();
  const t = fakeTimer();
  const lines = [];
  guardQuit(app, { timer: t.timer, proc: new EventEmitter(), beforeExit: () => { throw new Error('gone'); }, log: (l) => lines.push(l) });
  app.emit('before-quit', {});
  t.fire();
  assert.deepEqual(app.exits, [0]);
  assert.ok(lines.some((l) => l.includes('gone')));
});
