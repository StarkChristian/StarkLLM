// First start of the StarkLLM app on a Mac, without Docker (used by desktop-mac.yml; also runs on a Mac by hand).
// Starts the app the way the Finder does (short PATH, no shell variables), and checks: it starts Ollama itself, the
// bundled engine gets ready, the web UI is shown and signed in, a scanned German letter is read (OCR) and found, the
// small model answers about it, quitting ends the engine, and nothing was written into the app.
//   node mac-first-start.mjs <StarkLLM.app> <a picture of a German letter (png)> <expected text in the answer> [out folder]
import { spawn, execFileSync } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { createRequire } from 'node:module';
import { catalogProblems } from './mac-first-start-core.mjs';
// the request of the desktop app, as the app itself makes it (desktop/engine-trust.js)
const { appRequest } = createRequire(import.meta.url)('../../desktop/engine-trust.js');

const [appPath, letter, expected, out = 'out'] = process.argv.slice(2);
const userData = path.join(os.homedir(), 'Library', 'Application Support', 'StarkLLM');
const log = path.join(userData, 'engine.log');
const api = 'http://127.0.0.1:5173';
const cdp = new URL('./cdp.mjs', import.meta.url).pathname;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const t0 = Date.now();
const say = (text) => console.log(`[${String(Math.round((Date.now() - t0) / 1000)).padStart(4)} s] ${text}`);
const read = (f) => { try { return fs.readFileSync(f, 'utf8'); } catch (e) { return ''; } };
const sh = (cmd, ...args) => { try { return String(execFileSync(cmd, args, { stdio: ['ignore', 'pipe', 'pipe'] })).trim(); } catch (e) { return String(e.stdout || '').trim(); } };
const page = (expr) => { try { return JSON.parse(sh(process.execPath, cdp, expr) || 'null'); } catch (e) { return null; } };
const fail = (text) => { throw new Error(text); };
async function until(what, seconds, check, every = 3000) {
  const end = Date.now() + seconds * 1000;
  for (;;) {
    const r = await check();
    if (r) return r;
    if (Date.now() > end) fail(`${what}: not within ${seconds} s`);
    await sleep(every);
  }
}

fs.mkdirSync(out, { recursive: true });
const binary = path.join(appPath, 'Contents', 'MacOS', 'StarkLLM');
const appFiles = () => sh('/usr/bin/find', appPath, '-type', 'f').split('\n').sort().join('\n');
const before = appFiles();
const env = { HOME: os.homedir(), USER: os.userInfo().username, TMPDIR: os.tmpdir(), PATH: '/usr/bin:/bin:/usr/sbin:/sbin',
  STARKLLM_UPDATE_CHECK: '0', STARKLLM_ASK_OFFLINE: '0' };
let app = null;
let exited = null;
let failure = null;
try {
  if (await fetch('http://127.0.0.1:11434/api/tags').then(() => true, () => false)) fail('Ollama runs already: the test is that StarkLLM starts it');
  const appOut = fs.openSync(path.join(out, 'app.log'), 'w');
  // 256 open files, as for an app the Finder starts
  app = spawn('/bin/sh', ['-c', 'ulimit -Sn 256; exec "$0" --remote-debugging-port=9333', binary], { env, stdio: ['ignore', appOut, appOut] });
  app.on('exit', (code, signal) => { exited = `code ${code}, signal ${signal}`; });
  const alive = () => { if (exited) fail(`the app exited (${exited})`); };

  await until('engine ready', 900, () => {
    alive();
    const text = read(log);
    if (/engine package: |did not start|could not be downloaded/.test(text)) fail('the engine did not start');
    return /^\S+ Ready\.$/m.test(text);
  });
  say('engine ready');
  const text = read(log);
  if (/Checking Docker/.test(text)) fail('the app looked for Docker');
  if (/downloading the engine package/.test(text)) fail('the app downloaded an engine although it brings one');
  if (!/starting Ollama: /.test(text)) fail('the app did not start Ollama');
  for (const l of text.split('\n')) if (/Ollama|hardware:|models:/.test(l)) console.log('  ' + l.replace(/^\S+ /, ''));
  console.log('  hardware.json: ' + read(path.join(userData, 'data', 'hardware.json')).replace(/\s+/g, ' '));

  await until('the main page', 120, () => { alive(); return /^http:\/\/(localhost|127\.0\.0\.1):5173/.test(page('location.href') || ''); });
  await until('signed in', 60, () => page("!!localStorage.getItem('token')"));
  say('the main page is shown, signed in as the local user');
  await sleep(5000);
  sh('/usr/sbin/screencapture', '-x', path.join(out, 'main-page.png'));

  const engineLog = read(path.join(userData, 'engine-native.log'));
  const limit = (engineLog.match(/open files limit: (\d+)/) || [])[1];
  if (!(Number(limit) >= 4096)) fail(`open files limit of the engine: ${limit}`);
  const python = sh('/bin/ps', '-axo', 'pid=,pgid=,rss=,command=').split('\n').filter((l) => l.includes('serve_native.py'));
  if (python.length !== 1 || !python[0].includes(path.join(appPath, 'Contents', 'Resources', 'engine-native', 'runtime', 'bin', 'python3'))) fail(`engine process: ${python.join(' | ')}`);
  const [pid, pgid, rss] = python[0].trim().split(/\s+/);
  if (pid !== pgid) fail('the engine is not its own process group');
  say(`engine: open files limit ${limit}, ${Math.round(Number(rss) / 1024)} MB`);

  // the page's bridge: Windows-only connections are not offered, the Keychain is there for secrets
  page("starkllmDesktop.connections.catalog('en').then((r) => { window.__cat = r; }), true");
  const cat = await until('the catalog', 60, () => page('window.__cat ? { entries: window.__cat.entries.map((e) => ({ id: e.id, here: e.here, marks: e.marks, runtimeReady: e.runtimeReady })), store: window.__cat.secretStore } : null'));
  const onMac = cat.entries.filter((e) => e.here !== false);
  say(`connections on the Mac: ${onMac.map((e) => e.id).join(', ')}; runtimes ready for ${onMac.filter((e) => e.runtimeReady).length}; secrets: ${cat.store}`);
  const problems = catalogProblems(cat.entries);
  if (problems.length) fail(problems.join('; '));

  // a scanned letter: OCR, search index, one question with the small model
  const secret = read(path.join(userData, 'secret.key')).trim();
  const call = async (method, url, { headers = {}, json, form, seconds = 600 } = {}) => {
    const res = await fetch(api + url, { method, headers: { ...headers, ...(json ? { 'Content-Type': 'application/json' } : {}) }, body: form || (json ? JSON.stringify(json) : undefined), signal: AbortSignal.timeout(seconds * 1000) });
    const body = await res.text();
    if (!res.ok) fail(`${method} ${url}: HTTP ${res.status} ${body.slice(0, 300)}`);
    return JSON.parse(body);
  };
  const version = await call('GET', '/api/v1/version');
  if (version.code_runner !== false) fail('the code runner must be off without Docker');
  const first = await appRequest({ apiUrl: api, secret, path: '/api/v1/auth/desktop-session', timeoutMs: 60000 });
  if (!first.ok) fail(`POST /api/v1/auth/desktop-session: HTTP ${first.status} ${(await first.text()).slice(0, 300)}`);
  const { access_token: token } = await first.json();
  const session = { Authorization: `Bearer ${token}` };
  const ws = await call('POST', '/api/v1/workspaces/', { headers: session, json: { name: 'Mac first start' } });
  const form = new FormData();
  form.append('file', new Blob([fs.readFileSync(letter)], { type: 'image/png' }), 'Rechnung.png');
  const doc = await call('POST', `/api/v1/documents/${ws.id}/upload`, { headers: session, form });
  const status = await until('the letter is indexed', 600, async () => {
    alive();
    const s = await call('GET', `/api/v1/documents/${ws.id}/documents/${doc.id}/status`, { headers: session });
    return /indexed|failed|error/i.test(s.status) && s;
  });
  if (!/indexed/i.test(status.status)) fail(`the letter was not indexed: ${JSON.stringify(status)}`);
  const content = JSON.stringify(await call('GET', `/api/v1/documents/${ws.id}/documents/${doc.id}/content`, { headers: session }));
  if (!content.includes(expected)) fail(`OCR did not read "${expected}": ${content.slice(0, 600)}`);
  say(`the scanned letter was read (OCR) and indexed; "${expected}" is in its text`);

  await call('PUT', '/api/v1/connections', { headers: session, json: { enabled: true } });
  const { key: appKey } = await call('POST', '/api/v1/connections/keys', { headers: session, json: { name: 'mac first start' } });
  console.log(`::add-mask::${appKey}`);
  const asked = Date.now();
  const answer = await call('POST', '/v1/chat/completions', { headers: { Authorization: `Bearer ${appKey}` }, seconds: 900,
    json: { model: 'starkllm-rag', temperature: 0, messages: [{ role: 'user', content: 'Wie hoch ist der Rechnungsbetrag in Euro?' }] } });
  const said = answer.choices[0].message.content;
  say(`answer after ${Math.round((Date.now() - asked) / 1000)} s: ${said}`);
  if (!said.includes(expected)) fail(`the answer does not contain "${expected}"`);
  sh('/usr/sbin/screencapture', '-x', path.join(out, 'after-answer.png'));

  // quitting ends the engine with the app
  const quitAt = Date.now();
  app.kill('SIGTERM');
  await until('the app ends', 30, () => exited, 250);
  await until('the engine ends', 10, () => !sh('/bin/ps', '-axo', 'command=').includes('serve_native.py'), 250);
  say(`quit: app and engine ended after ${((Date.now() - quitAt) / 1000).toFixed(1)} s (${exited})`);
  if (appFiles() !== before) fail('files were written into the app (that breaks its signature)');
  execFileSync('/usr/bin/codesign', ['--verify', '--deep', '--strict', appPath], { stdio: 'inherit' });
  say('nothing was written into the app, its signature is intact');
} catch (e) {
  failure = e;
  console.log(`FAILED: ${e.message}`);
  sh('/usr/sbin/screencapture', '-x', path.join(out, 'failed.png'));
  console.log('page: ' + JSON.stringify(page('location.href.slice(0, 80) + " | " + document.body.innerText.slice(0, 800)')));
} finally {
  for (const f of ['engine.log', 'engine-native.log']) if (fs.existsSync(path.join(userData, f))) fs.copyFileSync(path.join(userData, f), path.join(out, f));
  if (failure) {
    console.log('--- engine.log\n' + read(log).split('\n').slice(-40).join('\n'));
    console.log('--- engine-native.log\n' + read(path.join(userData, 'engine-native.log')).split('\n').slice(-60).join('\n'));
    console.log('--- app.log\n' + read(path.join(out, 'app.log')).split('\n').slice(-30).join('\n'));
  }
  if (app && !exited) app.kill('SIGKILL');
  process.exit(failure ? 1 : 0);
}
