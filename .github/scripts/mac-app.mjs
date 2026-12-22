// What the Mac scenario tests share (docs/macos-test-plan.md): start the packed app the way the Finder does, look at and
// press things in its window through the debugging port, talk to the engine as the app does, quit. Runs on a Mac with
// Node 22 or newer; uses the user folder of the account it runs under, so only on a test account or a CI runner.
import { spawn, execFileSync } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { createRequire } from 'node:module';
// the request of the desktop app, as the app itself makes it (desktop/engine-trust.js)
const { appRequest } = createRequire(import.meta.url)('../../desktop/engine-trust.js');

let dataFolder = path.join(os.homedir(), 'Library', 'Application Support', 'StarkLLM');
export const userData = () => dataFolder;
export const setUserData = (dir) => { dataFolder = dir; }; // with --user-data-dir
export const engineLog = () => path.join(dataFolder, 'engine.log');
export const nativeLog = () => path.join(dataFolder, 'engine-native.log');
export const api = 'http://127.0.0.1:5173';
export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
export const read = (f) => { try { return fs.readFileSync(f, 'utf8'); } catch (e) { return ''; } };
export const sh = (cmd, ...args) => { try { return String(execFileSync(cmd, args, { stdio: ['ignore', 'pipe', 'pipe'], maxBuffer: 64 * 1024 * 1024 })).trim(); } catch (e) { return String(e.stdout || '').trim(); } };

const t0 = Date.now();
export const say = (text) => console.log(`[${String(Math.round((Date.now() - t0) / 1000)).padStart(4)} s] ${text}`);
export function fail(text) { throw new Error(text); }
export function must(ok, text) { if (!ok) fail(text); }

export async function until(what, seconds, check, every = 1000) {
  const end = Date.now() + seconds * 1000;
  for (;;) {
    const r = await check();
    if (r) return r;
    if (Date.now() > end) fail(`${what}: not within ${seconds} s`);
    await sleep(every);
  }
}

// one debugging connection: { send(method, params), close() }
async function debugSocket(url) {
  const ws = new WebSocket(url);
  await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = () => reject(new Error('debugging connection failed')); });
  let id = 0;
  const waiting = new Map();
  ws.onmessage = (m) => {
    const d = JSON.parse(m.data);
    if (waiting.has(d.id)) { waiting.get(d.id)(d); waiting.delete(d.id); }
  };
  return {
    send: (method, params = {}, seconds = 30) => new Promise((resolve, reject) => {
      const n = ++id;
      const timer = setTimeout(() => { waiting.delete(n); reject(new Error(`${method}: no answer`)); }, seconds * 1000);
      waiting.set(n, (d) => { clearTimeout(timer); if (d.error) reject(new Error(`${method}: ${d.error.message}`)); else resolve(d.result); });
      ws.send(JSON.stringify({ id: n, method, params }));
    }),
    close: () => ws.close(),
  };
}

async function evaluate(socket, expression, { seconds = 30, ...params } = {}) {
  const r = await socket.send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true, ...params }, seconds);
  if (r.exceptionDetails) fail(`in the app: ${(r.exceptionDetails.exception && r.exceptionDetails.exception.description) || r.exceptionDetails.text}`);
  return r.result.value;
}

// the engines of the apps this test started (from their own Resources), also one left alone after its app was killed;
// an engine of another copy of StarkLLM on the same Mac is not counted, measured or ended
const ownApps = new Set();
export const engineProcesses = () => sh('/bin/ps', '-axww', '-o', 'pid=,ppid=,pgid=,rss=,command=').split('\n')
  .filter((l) => l.includes('serve_native.py') && [...ownApps].some((a) => l.includes(a)))
  .map((l) => { const [pid, ppid, pgid, rss] = l.trim().split(/\s+/).map(Number); return { pid, ppid, pgid, rss }; });

// the app, started with a short PATH and without the shell's variables; env adds test variables of the app
export function launch(appPath, { out, env = {}, name = 'app', args = [] } = {}) {
  for (const p of [path.resolve(appPath), fs.realpathSync(appPath)]) ownApps.add(path.join(p, 'Contents', 'Resources') + path.sep);
  fs.mkdirSync(out, { recursive: true });
  const fd = fs.openSync(path.join(out, `${name}.log`), 'a');
  const child = spawn(path.join(appPath, 'Contents', 'MacOS', 'StarkLLM'), [...(args.some((a) => a.startsWith('--remote-debugging-port')) ? [] : ['--remote-debugging-port=9333', '--inspect=127.0.0.1:9444']), ...args], {
    env: { HOME: os.homedir(), USER: os.userInfo().username, TMPDIR: os.tmpdir(), PATH: '/usr/bin:/bin:/usr/sbin:/sbin',
      STARKLLM_UPDATE_CHECK: '0', STARKLLM_ASK_OFFLINE: '0', ...env },
    stdio: ['ignore', fd, fd],
  });
  const app = { child, exited: null, logFrom: read(engineLog()).length };
  child.on('exit', (code, signal) => { app.exited = `code ${code}, signal ${signal}`; });
  app.alive = () => { if (app.exited) fail(`the app exited (${app.exited})`); };
  // the part of engine.log written since this start
  app.log = () => read(engineLog()).slice(app.logFrom);
  app.page = async (expression, opts) => {
    const targets = await (await fetch('http://127.0.0.1:9333/json', { signal: AbortSignal.timeout(5000) })).json();
    const t = targets.find((x) => x.type === 'page');
    if (!t) return null;
    const s = await debugSocket(t.webSocketDebuggerUrl);
    try { return await evaluate(s, expression, opts); } finally { s.close(); }
  };
  // quiet: null while the window is not there or is loading another page
  app.tryPage = (expression) => app.page(expression).catch(() => null);
  app.main = async (expression, opts) => {
    const [t] = await (await fetch('http://127.0.0.1:9444/json', { signal: AbortSignal.timeout(5000) })).json();
    const s = await debugSocket(t.webSocketDebuggerUrl);
    try { return await evaluate(s, expression, { includeCommandLineAPI: true, ...opts }); } finally { s.close(); }
  };
  // the page at this size until the next call (null: the size of the window). The size ends with the debugging connection
  // that set it, so that one stays open: what is measured afterwards is measured at that size
  let sized = null;
  app.viewport = async (size) => {
    if (sized) { sized.close(); sized = null; }
    if (!size) return;
    const targets = await (await fetch('http://127.0.0.1:9333/json')).json();
    sized = await debugSocket(targets.find((x) => x.type === 'page').webSocketDebuggerUrl);
    await sized.send('Emulation.setDeviceMetricsOverride', { width: size.width, height: size.height, deviceScaleFactor: 1, mobile: false });
    await until(`a page of ${size.width}x${size.height}`, 10, () => app.tryPage(`innerWidth === ${size.width} && innerHeight === ${size.height}`), 200);
  };
  app.screenshot = async (file) => {
    const targets = await (await fetch('http://127.0.0.1:9333/json')).json();
    const s = await debugSocket(targets.find((x) => x.type === 'page').webSocketDebuggerUrl);
    try {
      const { data } = await s.send('Page.captureScreenshot', { format: 'png' });
      fs.writeFileSync(path.join(out, file), Buffer.from(data, 'base64'));
    } finally { s.close(); }
  };
  app.ready = async (seconds = 600) => {
    await until('engine ready', seconds, () => {
      app.alive();
      if (/did not start|could not be downloaded|engine package: /.test(app.log())) fail(`the engine did not start: ${app.log().slice(-600)}`);
      return /^\S+ (Ready\.|StarkLLM is already running\.)$/m.test(app.log());
    });
    await until('the main page', 90, async () => { app.alive(); return /^http:\/\/(localhost|127\.0\.0\.1):5173/.test((await app.tryPage('location.href')) || ''); });
    await until('signed in', 60, () => app.tryPage("!!localStorage.getItem('token')"));
  };
  app.quit = async (seconds = 40) => {
    const at = Date.now();
    if (!app.exited) app.child.kill('SIGTERM');
    await until('the app ends', seconds, () => app.exited, 200);
    await until('the engine ends', 15, () => !engineProcesses().length, 200);
    return (Date.now() - at) / 1000;
  };
  return app;
}

// calls of the engine as the local user of the app
export async function session() {
  const secret = read(path.join(userData(), 'secret.key')).trim();
  const call = async (method, url, { headers = {}, json, form, seconds = 600, raw = false, expect = null } = {}) => {
    const res = await fetch(api + url, { method, headers: { ...headers, ...(json ? { 'Content-Type': 'application/json' } : {}) }, body: form || (json ? JSON.stringify(json) : undefined), signal: AbortSignal.timeout(seconds * 1000) });
    if (expect) return { status: res.status, body: await res.text(), headers: res.headers };
    if (!res.ok) fail(`${method} ${url}: HTTP ${res.status} ${(await res.text()).slice(0, 300)}`);
    if (raw) return { headers: res.headers, data: Buffer.from(await res.arrayBuffer()) };
    const body = await res.text();
    const value = body ? JSON.parse(body) : null;
    if (value && typeof value === 'object') Object.defineProperty(value, 'responseHeaders', { value: res.headers, enumerable: false });
    return value;
  };
  const first = await appRequest({ apiUrl: api, secret, path: '/api/v1/auth/desktop-session', timeoutMs: 60000 });
  if (!first.ok) fail(`POST /api/v1/auth/desktop-session: HTTP ${first.status} ${(await first.text()).slice(0, 300)}`);
  const { access_token: token } = await first.json();
  const auth = { Authorization: `Bearer ${token}` };
  return {
    call: (method, url, opts = {}) => call(method, url, { ...opts, headers: { ...auth, ...(opts.headers || {}) } }),
    workspace: async (name) => (await call('POST', '/api/v1/workspaces/', { headers: auth, json: { name } })).id,
    upload: async (ws, file, name = path.basename(file), type = 'application/octet-stream') => {
      const form = new FormData();
      form.append('file', new Blob([Buffer.isBuffer(file) ? file : fs.readFileSync(file)], { type }), name);
      return call('POST', `/api/v1/documents/${ws}/upload`, { headers: auth, form });
    },
    indexed: async (ws, id, seconds = 600) => {
      let last = null;
      const s = await until('the document is indexed', seconds, async () => {
        last = await call('GET', `/api/v1/documents/${ws}/documents/${id}/status`, { headers: auth });
        return /indexed|failed|error/i.test(last.status) && last;
      }).catch(async (e) => {
        // what the engine and Ollama were doing then
        const busy = sh('/bin/ps', '-axo', 'pcpu=,rss=,command=').split('\n').filter((l) => /serve_native|ollama/.test(l)).map((l) => l.trim().slice(0, 90)).join(' | ');
        fail(`${e.message}; its state: ${JSON.stringify(last)}; ${busy}`);
      });
      must(/indexed/i.test(s.status), `the document was not indexed: ${JSON.stringify(s)}`);
    },
    text: async (ws, id) => JSON.stringify(await call('GET', `/api/v1/documents/${ws}/documents/${id}/content`, { headers: auth })),
    ask: async (ws, message, extra = {}) => {
      const r = await call('POST', '/api/v1/chat/', { headers: auth, seconds: 900, json: { workspace_id: ws, message, stream: false, temperature: 0, language: 'de', ...extra } });
      return { text: r.response, chat: r.chat_id, sources: decodeURIComponent(r.responseHeaders.get('x-ws-sources') || ''), warnings: decodeURIComponent(r.responseHeaders.get('x-doc-warnings') || '') };
    },
  };
}

// runs a scenario and leaves logs and a picture behind; the exit code says whether it passed
export async function scenario(out, run) {
  fs.mkdirSync(out, { recursive: true });
  const apps = [];
  const start = (appPath, opts = {}) => { const a = launch(appPath, { out, ...opts }); apps.push(a); return a; };
  let failure = null;
  try {
    await run(start);
  } catch (e) {
    failure = e;
    console.log(`FAILED: ${e.message}`);
    const last = apps.at(-1);
    if (last && !last.exited) {
      console.log('page: ' + JSON.stringify(await last.tryPage('location.href.slice(0, 80) + " | " + document.body.innerText.slice(0, 600)')));
      await last.screenshot('failed.png').catch(() => {});
    }
    console.log('--- engine.log\n' + read(engineLog()).split('\n').slice(-40).join('\n'));
    console.log('--- engine-native.log\n' + read(nativeLog()).split('\n').slice(-60).join('\n'));
    for (const f of fs.readdirSync(out).filter((n) => n.endsWith('.log'))) console.log(`--- ${f}\n` + read(path.join(out, f)).split('\n').slice(-25).join('\n'));
  }
  for (const f of [engineLog(), nativeLog()]) if (fs.existsSync(f)) fs.copyFileSync(f, path.join(out, path.basename(f)));
  for (const a of apps) if (!a.exited) a.child.kill('SIGKILL');
  for (const p of engineProcesses()) { try { process.kill(p.pid, 'SIGKILL'); } catch (e) { /* gone */ } }
  process.exit(failure ? 1 : 0);
}
