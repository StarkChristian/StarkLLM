// After a restored backup: the window on the person's own PC stays signed in, everybody else is told what to do.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { registerHooks } from 'node:module';

registerHooks({
  resolve(spec, context, next) {
    if (spec === '../i18n') return { url: 'data:text/javascript,' + encodeURIComponent('export const t = (s, v = {}) => s.replace(/\\{(\\w+)\\}/g, (_, k) => v[k]);'), shortCircuit: true };
    if (spec === './bidi') return next('./bidi.js', context);
    return next(spec, context);
  },
});
const store = () => { const m = new Map(); return { getItem: (k) => m.get(k) ?? null, setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k) }; };
globalThis.localStorage = store();
globalThis.sessionStorage = store();
const { renewSession, continueOnThisPc, sessionAfterRestore, restoredNotice, forgetRestored } = await import('../src/utils/renewSession.js');

const app = (answer) => { const calls = []; return { calls, renewSession: async (x) => { calls.push(x); if (answer instanceof Error) throw answer; return answer; } }; };
const engine = (good) => async (url, o) => { const ok = good.includes(o.headers.Authorization.slice(7)); return { ok, status: ok ? 200 : 401 }; };
const source = (p) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');

test('many refused requests at once ask the desktop app once', async () => {
  const desktop = app({ token: 'NEW-1' });
  assert.deepEqual(await Promise.all([1, 2, 3].map(() => renewSession('OLD-1', { desktop }))), ['NEW-1', 'NEW-1', 'NEW-1']);
  assert.deepEqual(desktop.calls, ['OLD-1']);
});

test('a new session that is refused too is not renewed again: no loop', async () => {
  const desktop = app({ token: 'NEW-2' });
  await renewSession('OLD-2', { desktop });
  assert.equal(await renewSession('NEW-2', { desktop }), null);
  assert.deepEqual(desktop.calls, ['OLD-2']);
});

test('without the desktop app, without a session and when it refuses there is none', async () => {
  assert.equal(await renewSession('OLD-3', { desktop: null }), null);
  assert.equal(await renewSession('OLD-3', { desktop: {} }), null);
  assert.equal(await renewSession('', { desktop: app({ token: 'X' }) }), null);
  assert.equal(await renewSession('OLD-3', { desktop: app({ error: 'refused' }) }), null);
  assert.equal(await renewSession('OLD-3', { desktop: app(new Error('gone')) }), null);
});

test('the button: a session that works, a new one for a dead one, or nothing (the page then says so)', async () => {
  const desktop = app({ token: 'NEW-4' });
  assert.equal(await continueOnThisPc('GOOD', { desktop, fetchImpl: engine(['GOOD']) }), 'GOOD');
  assert.deepEqual(desktop.calls, []);
  assert.equal(await continueOnThisPc('DEAD-4', { desktop, fetchImpl: engine([]) }), 'NEW-4');
  assert.equal(await continueOnThisPc('DEAD-5', { desktop: app({ error: 'refused' }), fetchImpl: engine([]) }), null);
  assert.equal(await continueOnThisPc('GOOD', { desktop, fetchImpl: async () => { throw new TypeError('x'); } }), null);
  assert.equal(await continueOnThisPc('GOOD', { desktop, fetchImpl: async () => ({ ok: false, status: 423 }) }), null);
});

test('after a restore the page is loaded with the new session', async () => {
  localStorage.setItem('token', 'OLD-6');
  assert.equal(await sessionAfterRestore('OLD-6', { desktop: app({ token: 'NEW-6' }), fetchImpl: engine([]) }), 'NEW-6');
  assert.equal(localStorage.getItem('token'), 'NEW-6');
  assert.equal(restoredNotice(null), '');
});

test('after a restore that did not change the account nothing is asked', async () => {
  const desktop = app({ token: 'X' });
  assert.equal(await sessionAfterRestore('SAME', { desktop, fetchImpl: engine(['SAME']) }), 'SAME');
  assert.deepEqual(desktop.calls, []);
});

test('who has to sign in after a restore reads with what, in a browser and in the app', async () => {
  localStorage.setItem('token', 'OLD-7');
  assert.equal(await sessionAfterRestore('OLD-7', { desktop: null, fetchImpl: engine([]) }), 'OLD-7');
  assert.equal(localStorage.getItem('token'), 'OLD-7');
  assert.match(restoredNotice(null), /name and password from the backup\..*docker compose exec backend python -m app\.local_password/);
  assert.match(restoredNotice({}), /name and password from the backup\..*close StarkLLM completely/);
  assert.doesNotMatch(restoredNotice({}), /docker/);
  forgetRestored();
  assert.equal(restoredNotice(null), '');
});

test('a refused request asks for a new session; signing out by hand never does', () => {
  const page = source('App.jsx');
  assert.doesNotMatch(page, /status === 401\) ?\{?\s*handleLogout/);
  assert.equal((page.match(/onLogout=\{handleLogout\}/g) || []).length, 3);
  const body = (name) => page.slice(page.indexOf(name), page.indexOf('\n  };', page.indexOf(name)));
  assert.doesNotMatch(body('const handleLogout ='), /renewSession|sessionEnded/);
  assert.match(body('const handleLogout ='), /localStorage\.removeItem\('token'\)/);
  // what comes back after the sign-out finds no session any more
  assert.match(body('const sessionEnded ='), /stored\(\) === token \? await renewSession\(token\) : null/);
  assert.match(body('const sessionEnded ='), /if \(stored\(\) !== token\)[^\n]*return;/);
});

test('the sign-in page says when the button did not work, and both restores look after the session', () => {
  const login = source('components/LoginSignup.jsx');
  assert.match(login, /onClick=\{continueHere\}/);
  assert.match(login, /else setError\(t\('StarkLLM could not sign you in\./);
  assert.match(login, /useState\(\(\) => restoredNotice\(\)\)/);
  for (const file of ['BackupRestoreSettings', 'EncryptedBackupSettings']) assert.match(source(`components/${file}.jsx`), /await sessionAfterRestore\(token\)/, file);
});
