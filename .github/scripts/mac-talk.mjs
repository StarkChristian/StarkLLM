// Talk mode on a Mac with nobody at it (device check of #996, #1000 and #1106): holding to speak, and interrupting the
// spoken answer by speaking. Runs next to the user's own StarkLLM without touching it.
// Speech is made on this Mac with its own synthetic voices (`say`, no download, no real person's voice):
//   part A: the clip is given to the app as its microphone (Chromium's fake capture device; the real microphone is
//           not opened), so the Talk-mode steps can be timed exactly;
//   part B: the clip is played on the Mac's own speaker (`afplay`) while the app listens on the real microphone, so
//           the app's own voice comes back into the microphone as it would in a room (interrupting by speaking).
//   node mac-talk.mjs <StarkLLM.app of the test build> <out folder> [check|a|b|all]
// (Node 22; nothing to install; mac-talk-core.mjs next to it)
//
// The user's own StarkLLM is never touched:
// - it stops at once when any StarkLLM (app or engine) is running, or when a port it needs is taken;
// - the test build runs as a separate test copy (--starkllm-profile, desktop/test-profile.js): all its files go to a
//   new temporary folder, with its own ports (UI 5273, API 8100, debugging 9333), and with a stand-in key store
//   (--use-mock-keychain), so nothing is read from or written to the user's Keychain;
// - that folder starts "fully offline" (its own privacy.json), so the app downloads no AI model and no speech model;
// - the user's Ollama is only used, never started or stopped: the run stops when it is not running already;
// - only the speech model "base" is accepted, and only when it is already on this Mac; the run stops otherwise;
// - it stops (ends) only the processes it started itself and their children (mac-talk-core.mjs), and none at all when
//   it started nothing; it refuses an app in an Applications folder, which is the user's own;
// - it deletes nothing but the temporary folder it made itself; it changes no Mac setting (the speaker volume is only
//   read; part B is skipped when it is muted or very low).
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawn, execFile, execFileSync } from 'node:child_process';
import { parsePs, descendants, toStop, runningStarkLLM, refusedApp, PANEL, TALK_BUTTON, TALK_GEAR, TO_CHAT, CLOSE_TOUR } from './mac-talk-core.mjs';

const [appArg, outArg = 'out-talk', part = 'check'] = process.argv.slice(2);
if (!appArg || !fs.existsSync(path.join(appArg, 'Contents', 'MacOS', 'StarkLLM'))) {
  console.log('usage: node mac-talk.mjs <StarkLLM.app> <out folder> [check|a|b|all]');
  process.exit(2);
}
const APP = fs.realpathSync(appArg);
const refused = refusedApp(APP, os.homedir());
if (refused) { console.log(`STOPPED: ${APP} is ${refused}; nothing was started`); process.exit(2); }
const out = path.resolve(outArg);
fs.mkdirSync(out, { recursive: true });
const PORTS = { ui: 5273, api: 8100, cdp: 9333 };

const t0 = Date.now();
const say = (text) => console.log(`[${String(Math.round((Date.now() - t0) / 1000)).padStart(4)} s] ${text}`);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const sh = (cmd, ...args) => { try { return String(execFileSync(cmd, args, { stdio: ['ignore', 'pipe', 'pipe'], maxBuffer: 64 * 1024 * 1024 })).trim(); } catch (e) { return String(e.stdout || '').trim(); } };
const read = (f) => { try { return fs.readFileSync(f, 'utf8'); } catch { return ''; } };
class Stop extends Error {}
const must = (ok, text) => { if (!ok) throw new Stop(text); };
const row = (r) => { say(JSON.stringify(r)); fs.appendFileSync(path.join(out, 'turns.jsonl'), JSON.stringify({ at: new Date().toISOString(), ...r }) + '\n'); };
async function until(what, seconds, check, every = 500) {
  const end = Date.now() + seconds * 1000;
  for (;;) {
    const r = await check();
    if (r) return r;
    if (Date.now() > end) throw new Error(`${what}: not within ${seconds} s`);
    await sleep(every);
  }
}

// ---- before anything starts
const processes = () => parsePs(sh('/bin/ps', '-axww', '-o', 'pid=,ppid=,command='));
const otherStarkLLM = () => runningStarkLLM(processes(), process.pid);
const portTaken = (port) => sh('/usr/sbin/lsof', '-nP', `-iTCP:${port}`, '-sTCP:LISTEN') !== '';
function baseModelHere() {
  const snaps = path.join(os.homedir(), '.cache', 'huggingface', 'hub', 'models--Systran--faster-whisper-base', 'snapshots');
  return fs.existsSync(snaps) && fs.readdirSync(snaps).some((s) => fs.existsSync(path.join(snaps, s, 'model.bin')));
}
function freeGb() {
  const line = sh('/bin/df', '-k', os.homedir()).split('\n')[1] || '';
  return Math.floor(Number(line.trim().split(/\s+/)[3] || 0) / 1024 / 1024);
}
async function preflight() {
  const running = otherStarkLLM();
  must(!running.length, `StarkLLM is running (${running.map((p) => p.pid).join(', ')}); stopped before anything was started`);
  for (const [name, port] of Object.entries(PORTS)) must(!portTaken(port), `port ${port} (${name}) is taken; stopped before anything was started`);
  must(baseModelHere(), 'the speech model "base" is not on this Mac; stopped before anything was started, nothing is downloaded');
  const gb = freeGb();
  must(gb >= 32, `only ${gb} GB free (the rule is at least 30 GB); stopped before anything was started`);
  // the user's Ollama must already be running with its models: the test copy only uses it (read only). If it were
  // not running, the test copy would start the user's Ollama itself, and that is not done here
  const tags = await fetch('http://127.0.0.1:11434/api/tags', { signal: AbortSignal.timeout(5000) }).then((r) => r.json()).catch(() => null);
  const installed = tags && Array.isArray(tags.models) ? tags.models.map((m) => m.name) : null;
  must(installed && installed.length, 'Ollama is not running or has no model; stopped before anything was started (it is not started here)');
  row({ case: 'preflight', free_gb: gb, base_model: true, ollama_models: installed });
}

// ---- clips, made with a voice already on this Mac
// an ordinary voice first: the list starts with the Mac's joke voices ("Albert"), whose words are not understood
const ORDINARY = ['Samantha', 'Daniel', 'Anna'];
function voiceFor(locale) {
  const names = sh('/usr/bin/say', '-v', '?').split('\n').map((line) => /^(.+?)\s+([a-z]{2}_[A-Z0-9]+)\s+#/.exec(line)).filter((m) => m && m[2] === locale).map((m) => m[1].trim());
  return names.find((n) => ORDINARY.some((o) => n === o || n.startsWith(`${o} `))) || names[0] || null;
}
function clip(name, voice, text) {
  const file = path.join(out, `${name}.wav`);
  sh('/usr/bin/say', '-v', voice, '-o', file, '--file-format=WAVE', '--data-format=LEI16@48000', `[[slnc 300]] ${text} [[slnc 1200]]`);
  must(fs.existsSync(file) && fs.statSync(file).size > 48000, `the clip ${name} could not be made with the voice ${voice}`);
  return { file, ms: Math.round(((fs.statSync(file).size - 44) / 96000) * 1000) };
}
const play = (file) => new Promise((resolve) => execFile('/usr/bin/afplay', [file], () => resolve()));

// ---- the test copy of the app, in its own temporary folder
let profile = null;
function makeProfile() {
  profile = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-talk-'));
  // fully offline from the first moment: no AI model and no speech model is downloaded (desktop/netguard.js)
  fs.writeFileSync(path.join(profile, 'privacy.json'), JSON.stringify({ offline: true, asked: true, level: 'offline' }));
  row({ case: 'profile', folder: profile });
}
function removeProfile() {
  // only the folder this script made: under the temporary folder, with its own prefix
  if (profile && path.basename(profile).startsWith('starkllm-talk-') && path.dirname(path.resolve(profile)) === path.resolve(os.tmpdir())) {
    for (const f of ['engine.log', 'engine-native.log']) if (fs.existsSync(path.join(profile, f))) fs.copyFileSync(path.join(profile, f), path.join(out, f));
    fs.rmSync(profile, { recursive: true, force: true });
  }
}
// the processes this run started: its launches, everything seen below them, and what names its own folder
const launched = new Set();
const known = new Map();
function remember() {
  const list = processes();
  const below = descendants(list, launched);
  for (const p of list) if (below.has(p.pid)) known.set(p.pid, p.command);
}
const mine = () => toStop(processes(), { launched, known, profile, self: process.pid });
const stopMine = () => { for (const pid of mine()) { try { process.kill(pid, 'SIGKILL'); } catch { /* gone */ } } };

function launch(extra = []) {
  const fd = fs.openSync(path.join(out, 'app.log'), 'a');
  const child = spawn(path.join(APP, 'Contents', 'MacOS', 'StarkLLM'),
    [`--starkllm-profile=${profile}`, `--remote-debugging-port=${PORTS.cdp}`, '--use-mock-keychain', ...extra], {
      env: { HOME: os.homedir(), USER: os.userInfo().username, TMPDIR: os.tmpdir(), PATH: '/usr/bin:/bin:/usr/sbin:/sbin',
        STARKLLM_UI_PORT: String(PORTS.ui), STARKLLM_API_PORT: String(PORTS.api), STARKLLM_UPDATE_CHECK: '0', STARKLLM_ASK_OFFLINE: '0' },
      stdio: ['ignore', fd, fd],
    });
  if (child.pid) launched.add(child.pid);
  const app = { child, exited: null, logFrom: read(path.join(profile, 'engine.log')).length };
  child.on('exit', (code, signal) => { app.exited = `code ${code}, signal ${signal}`; });
  app.log = () => read(path.join(profile, 'engine.log')).slice(app.logFrom);
  app.quit = async () => {
    remember();
    if (!app.exited) child.kill('SIGTERM');
    await until('the test app ends', 40, () => app.exited, 200).catch(() => { child.kill('SIGKILL'); });
    await until('its engine ends', 20, () => !mine().length, 300).catch(stopMine);
  };
  return app;
}

// ---- the window, through the debugging port (real mouse and key input, as a user gives it)
async function cdp() {
  const t = (await (await fetch(`http://127.0.0.1:${PORTS.cdp}/json`, { signal: AbortSignal.timeout(5000) })).json()).find((x) => x.type === 'page');
  if (!t) return null;
  const ws = new WebSocket(t.webSocketDebuggerUrl);
  await new Promise((ok, no) => { ws.onopen = ok; ws.onerror = () => no(new Error('debugging connection failed')); });
  let id = 0;
  const wait = new Map();
  ws.onmessage = (m) => { const d = JSON.parse(m.data); if (wait.has(d.id)) { wait.get(d.id)(d); wait.delete(d.id); } };
  const send = (method, params = {}) => new Promise((ok, no) => {
    const n = ++id;
    const timer = setTimeout(() => { wait.delete(n); no(new Error(`${method}: no answer`)); }, 30000);
    wait.set(n, (d) => { clearTimeout(timer); if (d.error) no(new Error(`${method}: ${d.error.message}`)); else ok(d.result); });
    ws.send(JSON.stringify({ id: n, method, params }));
  });
  const js = async (expression) => { const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true }); return r.result && r.result.value; };
  const shot = async (file) => { const { data } = await send('Page.captureScreenshot', { format: 'png' }); fs.writeFileSync(path.join(out, file), Buffer.from(data, 'base64')); };
  return { send, js, shot, close: () => ws.close() };
}
const tryCdp = () => cdp().catch(() => null);

async function started(extra = []) {
  const app = launch(extra);
  await until('engine ready', 600, () => {
    remember();   // every second: an engine that outlives an app that ends while starting is still known as ours
    if (app.exited) throw new Error(`the test app exited (${app.exited})`);
    if (/did not start|could not be downloaded|engine package: /.test(app.log())) throw new Error(`the engine did not start: ${app.log().slice(-400)}`);
    return /^\S+ Ready\.$/m.test(app.log());
  }, 1000);
  remember();
  let w = null;
  await until('the main page, signed in', 120, async () => {
    remember();
    if (w) w.close();
    w = await tryCdp();
    return w && (await w.js(`/^http:\\/\\/(localhost|127\\.0\\.0\\.1):${PORTS.ui}\\//.test(location.href) && !!localStorage.getItem('token')`).catch(() => false));
  }, 1000);
  const api = (method, url, body) => w.js(`fetch(${JSON.stringify(url)}, { method: ${JSON.stringify(method)}, headers: { Authorization: 'Bearer ' + localStorage.getItem('token'), 'Content-Type': 'application/json' }${body ? `, body: ${JSON.stringify(JSON.stringify(body))}` : ''} }).then(async (r) => ({ status: r.status, body: await r.json().catch(() => null) })).catch((e) => ({ status: 0, body: String(e) }))`);
  // the speech model "base" only: "automatic" could choose the larger one, which is not on this Mac
  const set = await api('PUT', '/api/v1/voice/languages', { model: 'base' });
  must(set && set.status === 200, `the speech model could not be set to "base": ${JSON.stringify(set)}`);
  // English texts in the test copy, so that the steps can be read, and no guided tour over the buttons (a fresh test
  // copy would show it); its own folder, the user's app is not affected
  if (await w.js("localStorage.getItem('starkllm_language') !== 'en' || localStorage.getItem('starkllm_tour_off') !== '1'")) {
    await w.js("localStorage.setItem('starkllm_language', 'en'); localStorage.setItem('starkllm_tour_off', '1')");
    await w.js('location.reload()');
    w.close();
    await sleep(4000);
    w = await until('the page again', 60, tryCdp, 1000);
  }
  return { app, w, api };
}

// ---- the Talk panel
const STEPS = [[/^Listening/, 'listening'], [/^Writing down/, 'hearing'], [/^Sending in a moment/, 'checking'], [/^Thinking/, 'thinking'], [/^Speaking/, 'speaking'], [/^(Hold the button|Tap the button)/, 'idle']];

function talk(w) {
  const step = async () => {
    const text = await w.js(`(() => { const p = ${PANEL}; return p ? p.querySelector('p[aria-live]').textContent : null; })()`);
    if (text === null) return 'closed';
    const hit = STEPS.find(([re]) => re.test(text));
    return hit ? hit[1] : `other: ${text}`;
  };
  const panelText = () => w.js(`(() => { const p = ${PANEL}; return p ? p.innerText : ''; })()`);
  // the questions that were sent: the user's own messages in the chat (not the chat's title in the sidebar, which shows
  // the first question too)
  const sent = (re) => w.js(`[...document.querySelectorAll('span.sr-only')].filter((x) => x.textContent === 'You wrote:' && x.parentElement.textContent.match(${re})).length`);
  const center = () => w.js("(() => { const b = document.querySelector('[data-jt=hold]'); const r = b.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()");
  const mouse = async (type) => { const [x, y] = await center(); await w.send('Input.dispatchMouseEvent', { type, x, y, button: 'left', clickCount: 1 }); };
  const key = async (type, k) => {
    const space = k === ' ';
    await w.send('Input.dispatchKeyEvent', { type, key: k, code: space ? 'Space' : 'Escape', windowsVirtualKeyCode: space ? 32 : 27, ...(space && type === 'keyDown' ? { text: ' ' } : {}) });
  };
  // a checkbox of the "Talk settings" behind the gear: opened for it and closed again
  const gear = (open) => w.js(`(() => { const g = (${PANEL}).querySelector('${TALK_GEAR}'); if ((g.getAttribute('aria-expanded') === 'true') !== ${open}) g.click(); })()`);
  const box = async (label, on) => {
    await gear(true); await sleep(300);
    const find = `[...(${PANEL}).querySelectorAll('label')].find((x) => x.textContent.includes(${JSON.stringify(label)}))`;
    await w.js(`(() => { const i = ${find}?.querySelector('input'); if (i && !i.disabled && i.checked !== ${on}) i.click(); })()`); await sleep(200);
    const now = await w.js(`${find}?.querySelector('input')?.checked ?? null`);
    await gear(false); await sleep(200);
    must(now === on, `the Talk setting "${label}" could not be set to ${on} (${now})`);
    return now;
  };
  const waitFor = async (want, ms) => { const end = Date.now() + ms; let s; while (Date.now() < end) { s = await step(); if (want(s)) return { s, at: Date.now() }; await sleep(80); } return { s, at: null }; };
  // the microphone is open: before the first question of a conversation the app first says that it is a computer program
  const listening = async () => { const r = await waitFor((s) => s === 'listening', 20000); if (!r.at) throw new Error(`the panel does not listen: ${r.s}`); };
  return {
    step, panelText, sent, box, listening, until: waitFor,
    focus: () => w.js("document.querySelector('[data-jt=hold]').focus()"),
    open: async () => {
      // a guided tour still open lies over the buttons: skip it (the clicks would miss the Talk button)
      await w.js(CLOSE_TOUR);
      // the app may start on the Dashboard: go to the Chat page first, where the message box is
      must((await w.js(TO_CHAT)) !== 'no chat item', 'the Chat item of the sidebar was not found');
      await until('the message box of the Chat page', 15, () => w.js(`!!${TALK_BUTTON}`), 200);
      await w.js(`${TALK_BUTTON}.click()`);
      await until('the Talk panel', 15, async () => (await step()) !== 'closed', 200);
      await sleep(400);
      must(await w.js("(() => { const a = document.activeElement; if (!a || a.tagName !== 'BUTTON') return false; a.dataset.jt = 'hold'; return true; })()"), 'the Talk button of the panel has no focus');
    },
    press: () => mouse('mousePressed'), release: () => mouse('mouseReleased'), move: () => mouse('mouseMoved'),
    keyDown: (k) => key('keyDown', k), keyUp: (k) => key('keyUp', k),
  };
}

// the speech model is here and loads; whether there is an English voice for the answers
async function ready(t, api) {
  const text = await t.panelText();
  must(!/speech model is (being fetched|not on this)/i.test(text), `the speech model is not ready (nothing is downloaded): ${text.slice(0, 200)}`);
  const prep = await api('POST', '/api/v1/voice/prepare?ui_language=en');
  must(prep && prep.body && prep.body.model === 'base' && prep.body.here, `the speech model "base" is not ready: ${JSON.stringify(prep)}`);
  return { voice: !/There is no voice for/i.test(text), model: prep.body.model };
}

// one spoken question in part A: hold, the clip plays as the microphone, let go; time to the first sound
async function askHold(t, q, how = 'mouse') {
  const n0 = await t.sent(q.re);
  if (how === 'space') { await t.focus(); await t.keyDown(' '); } else if (how === 'tap') { await t.move(); await t.press(); await t.release(); } else { await t.move(); await t.press(); }
  await t.listening();
  await sleep(q.ms + 300);
  if (how === 'space') await t.keyUp(' '); else if (how === 'tap') { await t.press(); await t.release(); } else await t.release();
  const letGo = Date.now();
  await sleep(300);   // the step after "Listening"; "idle" from here on means that the turn is over, also without a voice
  const first = await t.until((s) => s === 'speaking' || s === 'idle', 120000);
  const done = await t.until((s) => s === 'idle', 240000);
  const sent = (await t.sent(q.re)) - n0;
  return { ms: first.s === 'speaking' && first.at ? first.at - letGo : null, sent, end: done.s, ...(sent ? {} : { said: (await t.panelText()).split('\n').filter(Boolean).pop() }) };
}

async function partA(voices) {
  for (const q of voices.questions) {
    // Chromium's audio process runs in a sandbox of its own, which may not read the clip: the fake microphone would stay
    // silent. Off for this launch of the test copy only (the real microphone is not opened here); part B keeps it on
    const { app, w, api } = await started(['--use-fake-device-for-media-stream', `--use-file-for-fake-audio-capture=${q.file}%noloop`, '--disable-features=AudioServiceSandbox']);
    try {
      const t = talk(w);
      await t.open();
      const { voice, model } = await ready(t, api);
      // the fake microphone plays the clip each time it opens, also while the answer is spoken: with this on, the clip
      // would interrupt every answer and be sent again and again. Part B checks it with the real microphone
      await t.box('Interrupt by speaking', false);
      row({ case: 'talk-v1:setup', lang: q.lang, model, voice });
      await w.shot(`panel-idle-${q.lang}.png`);
      for (let i = 1; i <= 3; i += 1) { const r = await askHold(t, q); row({ case: 'talk-v1:hold', lang: q.lang, try: i, ...r, ok: r.sent === 1 && (!voice || r.ms !== null) }); }
      { const r = await askHold(t, q, 'space'); row({ case: 'talk-v1:space', lang: q.lang, try: 1, ...r, ok: r.sent === 1 }); }
      if (voice) {
        for (let i = 1; i <= 3; i += 1) {   // press while the answer is spoken: the voice stops, listening starts; Esc sends nothing
          const n0 = await t.sent(q.re);
          await t.move(); await t.press(); await t.listening(); await sleep(q.ms + 300); await t.release();
          await t.until((s) => s === 'speaking', 120000);
          await sleep(1500);
          if (i === 1) await w.shot(`panel-speaking-${q.lang}.png`);
          const at = Date.now(); await t.press();
          const r = await t.until((s) => s === 'listening', 3000);
          await t.focus(); await t.keyDown('Escape'); await t.release();
          await t.until((s) => s === 'idle', 10000);
          row({ case: 'talk-v1:stop', lang: q.lang, try: i, ms: r.at ? r.at - at : null, sent: (await t.sent(q.re)) - n0, ok: r.at !== null && r.at - at <= 1000 });
        }
      }
      { // shorter than a third of a second: nothing is sent
        const n0 = await t.sent(q.re);
        await t.move(); await t.press(); await sleep(200); await t.release(); await sleep(5000);
        const text = await t.panelText();
        const n1 = await t.sent(q.re);
        row({ case: 'talk-v1:short', lang: q.lang, try: 1, sent: n1 - n0, hint: /Hold the button while you speak/.test(text), ok: n1 === n0 });
      }
      { // Esc while listening: nothing is sent; Esc when idle: the panel closes
        const n0 = await t.sent(q.re);
        await t.focus(); await t.keyDown(' '); await sleep(1000);
        if (q.lang === 'en') await w.shot('panel-listening-en.png');
        await t.keyDown('Escape'); await t.keyUp(' '); await sleep(5000);
        const nothing = (await t.sent(q.re)) === n0;
        await t.focus(); await t.keyDown('Escape'); await sleep(800);
        const closed = (await t.step()) === 'closed';
        row({ case: 'talk-v1:esc', lang: q.lang, try: 1, nothing_sent: nothing, closed, ok: nothing && closed });
        await t.open();
      }
      { // tap to start and stop
        await t.box('Tap to start and stop', true);
        const r = await askHold(t, q, 'tap');
        await t.box('Tap to start and stop', false);
        row({ case: 'talk-v1:tap', lang: q.lang, try: 1, ...r, ok: r.sent === 1 });
      }
      if (voice) { // answers only written
        await t.box('Read answers aloud', false);
        const r = await askHold(t, q);
        await t.box('Read answers aloud', true);
        row({ case: 'talk-v1:mute', lang: q.lang, try: 1, sent: r.sent, spoke: r.ms !== null, ok: r.sent === 1 && r.ms === null });
      }
      if (q.lang === 'en') { // Persian page: mirrored
        await w.js("localStorage.setItem('starkllm_language', 'fa')"); await w.js('location.reload()');
        await sleep(4000);
        const w2 = await until('the page again', 60, tryCdp, 1000);
        const t2 = talk(w2);
        await t2.open();
        const dir = await w2.js(`getComputedStyle(${PANEL}).direction`);
        await w2.shot('panel-idle-fa.png');
        row({ case: 'talk-v1:rtl', lang: 'fa', try: 1, direction: dir, ok: dir === 'rtl' });
        w2.close();
      }
    } finally { w.close(); await app.quit(); }
  }
}

// part B: real speaker, real microphone
async function partB(voices) {
  const vol = sh('/usr/bin/osascript', '-e', 'get volume settings');   // read only
  const output = Number((/output volume:(\d+)/.exec(vol) || [])[1] || 0);
  if (/output muted:true/.test(vol) || output < 30) { row({ case: 'barge-v1:setup', skipped: `speaker muted or below 30 (${vol}); no setting is changed` }); return; }
  if (!/Input Channels/.test(sh('/usr/sbin/system_profiler', 'SPAudioDataType'))) { row({ case: 'barge-v1:setup', skipped: 'this Mac has no microphone' }); return; }
  const q = voices.long;
  const stop = voices.stop;
  const { app, w, api } = await started();
  try {
    const t = talk(w);
    await t.open();
    const { voice, model } = await ready(t, api);
    if (!voice) { row({ case: 'barge-v1:setup', skipped: 'no English voice in the test copy' }); return; }
    const on = await t.box('Interrupt by speaking', true);
    row({ case: 'barge-v1:setup', model, speaker_volume: output, interrupt_by_speaking: on });
    const ask = async () => { await t.move(); await t.press(); await t.listening(); await sleep(400); await play(q.file); await t.release(); return t.until((s) => s === 'speaking' || s === 'idle' || /^other/.test(s), 120000); };
    // the microphone works for the test build at all (macOS may ask once whether it may use it: never answered here)
    const first = await ask();
    if (first.s !== 'speaking') { row({ case: 'barge-v1:setup', skipped: `the app heard nothing through the microphone (${first.s}; ${(await t.panelText()).slice(0, 160)}). Microphone access may not be allowed for this build` }); return; }
    await t.until((s) => s === 'idle', 240000);
    for (let i = 1; i <= 10; i += 1) {   // nobody speaks: the voice must not interrupt itself
      const r = await ask();
      if (r.s !== 'speaking') { row({ case: 'barge-v1:silent-speaker', try: i, ok: false, note: r.s }); continue; }
      const end = await t.until((s) => s !== 'speaking' && s !== 'thinking', 240000);
      const falseStop = end.s === 'listening' || end.s === 'hearing';
      if (falseStop) { await t.focus(); await t.keyDown('Escape'); await t.until((s) => s === 'idle', 10000); }
      row({ case: 'barge-v1:silent-speaker', try: i, false_interruption: falseStop, ok: !falseStop });
    }
    for (let i = 1; i <= 5; i += 1) {    // a voice from the room says "stop" while the answer is spoken
      const r = await ask();
      if (r.s !== 'speaking') { row({ case: 'barge-v1:speak-speaker', try: i, ok: false, note: r.s }); continue; }
      await sleep(2000);
      const at = Date.now();
      const playing = play(stop.file);
      const hit = await t.until((s) => s === 'listening' || s === 'hearing', stop.ms + 3000);
      await playing;
      await t.focus(); await t.keyDown('Escape'); await t.until((s) => s === 'idle', 15000);
      row({ case: 'barge-v1:speak-speaker', try: i, ms: hit.at ? hit.at - at : null, missed: !hit.at, ok: Boolean(hit.at) });
    }
  } finally { w.close(); await app.quit(); }
}

let failure = null;
try {
  await preflight();
  const en = voiceFor('en_US') || voiceFor('en_GB');
  const de = voiceFor('de_DE');
  must(en, 'no English voice of the Mac for the clips (say -v ?); nothing is downloaded');
  const questions = [{ lang: 'en', re: '/what time is it/gi', ...clip('q-en', en, 'What time is it in Tokyo when it is noon in Berlin?') }];
  if (de) questions.push({ lang: 'de', re: '/wie spät ist es/gi', ...clip('q-de', de, 'Wie spät ist es in Tokio, wenn es in Berlin zwölf Uhr ist?') });
  const voices = { questions, long: clip('q-long', en, 'Explain in six sentences how a letter travels from Berlin to Tokyo.'), stop: clip('stop', en, 'Stop. Wait a moment, I have another question.') };
  row({ case: 'clips', en, de: de || 'none (German skipped)', ms: [...questions, voices.long, voices.stop].map((c) => c.ms) });
  makeProfile();
  if (part === 'check') {
    const { app, w, api } = await started();
    try { const t = talk(w); await t.open(); row({ case: 'check', ...(await ready(t, api)) }); await w.shot('check.png'); } finally { w.close(); await app.quit(); }
  }
  if (part === 'a' || part === 'all') await partA(voices);
  if (part === 'b' || part === 'all') await partB(voices);
} catch (e) {
  failure = e;
  console.log(`${e instanceof Stop ? 'STOPPED' : 'FAILED'}: ${e.message}`);
  if (profile) console.log('--- engine.log (test copy)\n' + read(path.join(profile, 'engine.log')).split('\n').slice(-30).join('\n'));
} finally {
  if (launched.size) stopMine();   // nothing at all when nothing was started (a stop in the preflight)
  removeProfile();
  row({ case: 'end', result: failure ? failure.message : 'done' });
}
process.exit(failure ? 1 : 0);
