// The n8n tutor (docs/n8n-tutor.md): StarkLLM builds a workflow in the NORMAL n8n editor, in front of the user, click
// by click, so a person learns n8n by watching. The AI only chose the template and its values (offerFor, from the
// call of create_workflow_simple and the user's message); the clicks are the designed steps of n8n-tutor-plans.js at
// the places the data file of this n8n version names (n8n-tutor/n8n-<major.minor>.json). A page that does not match
// (another version, a missing element) stops the tutor with an honest sentence; it never guesses a click.
//
// Pure: no Electron. The page is a driver (n8n-tutor.js for the app window, tools/n8n-tutor-try.js for Playwright,
// test/n8n-tutor.test.js for a stand-in editor):
//   open(url)                 load an address
//   state()                   { version, path, search, signin, title } of the page now
//   find(target, text)        { n } a numbered element | { missing } | { many }
//   click(n), type(n, value, enter)   like every web task (the pointer, the ring, real input); { stopped } when the
//                             user took over or the page changed meanwhile
//   count(target, text), text(target, text)
//   url()                     the address now
// It never activates or publishes a workflow, never types a password, and never runs anything but the one run that
// the template is for ("Execute", once).
const fs = require('fs');
const path = require('path');
const { PLANS, TEXTS: STOPS, textsIn, headlinesOf } = require('./n8n-tutor-plans');

const DATA_DIR = path.join(__dirname, 'n8n-tutor');
const FIND_MS = 8000; // n8n opens panels with a short animation: a target may come a moment after the click before it
const RUN_MS = 60000;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// the data files: { "3.5": {...} }
let files = null;
function dataFiles() {
  if (!files) {
    files = {};
    for (const f of fs.readdirSync(DATA_DIR)) {
      const m = /^n8n-(\d+\.\d+)\.json$/.exec(f);
      if (m) files[m[1]] = JSON.parse(fs.readFileSync(path.join(DATA_DIR, f), 'utf8'));
    }
  }
  return files;
}
// the data file for "3.5.4", or null
function dataFor(version) {
  const m = /^(\d+)\.(\d+)\.\d+$/.exec(String(version || ''));
  return m ? dataFiles()[`${Number(m[1])}.${Number(m[2])}`] || null : null;
}
const knownVersions = () => Object.keys(dataFiles()).sort().join(', ');

// ── what the AI chose: the template and its values ──
const TIME_RE = /^([01]\d|2[0-3]):([0-5]\d)$/;
const plainName = (s) => String(s || '').replace(/[\u0000-\u001f\u007f]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 80);
function webAddress(s) {
  const v = String(s || '').trim();
  if (!v || v.length > 500 || /\s/.test(v)) return '';
  try { const u = new URL(v); return u.protocol === 'http:' || u.protocol === 'https:' ? u.href : ''; } catch { return ''; }
}
// { template, values } from the app -> the same, checked, or null
function cleanTutor(input) {
  if (!input || typeof input !== 'object' || !Object.prototype.hasOwnProperty.call(PLANS, input.template)) return null;
  const v = input.values && typeof input.values === 'object' ? input.values : {};
  const time = TIME_RE.test(String(v.time || '')) ? String(v.time) : '';
  const url = webAddress(v.url);
  if (!time || !url) return null;
  return { template: input.template, values: { time, url, name: plainName(v.name) } };
}

// The call of create_workflow_simple (and the user's message, which fills what a small model left out) -> the tutor's
// template with its values, or null when the tutor has no designed steps for what it builds. The same planning as the
// background creation (n8n-simple.js plan, n8n-fill.js complete), so both build the same thing from the same words.
function offerFor(args, asked) {
  const simple = require('./n8n-simple');
  const fill = require('./n8n-fill');
  let c;
  try { c = fill.complete(simple.TEMPLATES, simple.normalize(args), asked); } catch { return null; }
  if (!c || c.ask) return null;
  const p = simple.plan(c.args);
  if (!p || p.error || !Array.isArray(p.nodes)) return null;
  const types = p.nodes.map((n) => String(n.type || '').replace(/^n8n-nodes-base\./, '')).join();
  if (types !== 'scheduleTrigger,rssFeedRead,aggregate,set' && types !== 'scheduleTrigger,rssFeedRead,aggregate') return null;
  const iv = p.nodes[0].parameters && p.nodes[0].parameters.rule && p.nodes[0].parameters.rule.interval;
  const r = Array.isArray(iv) && iv.length === 1 ? iv[0] : null;
  if (!r || r.field !== 'days' || Number(r.daysInterval === undefined ? 1 : r.daysInterval) !== 1) return null;
  const hour = Number(r.triggerAtHour === undefined ? 0 : r.triggerAtHour);
  const minute = Number(r.triggerAtMinute === undefined ? 0 : r.triggerAtMinute);
  if (!Number.isInteger(hour) || !Number.isInteger(minute) || hour < 0 || hour > 23 || minute < 0 || minute > 59) return null;
  const name = typeof c.args.name === 'string' ? plainName(c.args.name) : '';
  return cleanTutor({ template: 'news_text', values: { time: `${String(hour).padStart(2, '0')}:${String(minute).padStart(2, '0')}`, url: p.nodes[1].parameters && p.nodes[1].parameters.url, name } });
}

// ── the run ──
class Stop extends Error {
  constructor(text, kind = 'error') { super(text); this.kind = kind; }
}

// tutor: { template, values, base }; localTool: the address of this PC the user allowed for this task (webtask.js)
async function runTutor({ tutor, localTool = '', lang = '', page, ask = async () => ({ ok: false }), emit = () => {}, signal = {}, wait = sleep, pace = 1200, findMs = FIND_MS, runMs = RUN_MS }) {
  const t = textsIn(lang);
  const fail = (text, done = false) => { emit({ type: 'error', text, ...(done ? { built: true } : {}) }); return { status: 'error', text }; };
  const chosen = cleanTutor(tutor);
  if (!chosen) return fail(STOPS.invalid(t));
  let base = '';
  try { base = new URL(String(tutor.base || '')).origin; } catch { base = ''; }
  // only the n8n address the user allowed for local tools (Settings > Privacy & network), the same rule as every task
  if (!base || base.toLowerCase() !== String(localTool || '').toLowerCase()) return fail(`The address ${base || String(tutor.base || '')} of this PC is blocked and was not opened.`);
  const { template, values } = chosen;
  const plan = PLANS[template];
  const v = { ...values, name: values.name || plan.defaultName(t) };

  // the user took over ("Take over", Esc) or stopped: wait for "Hand back", or end
  const guard = async () => {
    if (signal.paused && typeof signal.untilResumed === 'function') await signal.untilResumed();
    if (signal.stopped) throw new Stop('', 'stopped');
  };
  const say = async (text) => { if (text) { emit({ type: 'step', action: 'tutor', detail: text, url: await page.url() }); await wait(pace); } };

  let built = false; // n8n has the whole workflow: a stop after that is no reason to create it a second time
  let ran = false;
  try {
    await guard();
    // 1. n8n's editor with a new workflow; n8n's own sign-in is the user's (StarkLLM never types the password)
    const data = await openEditor({ base, page, ask, t, guard, wait, findMs, emit });
    await say(STOPS.opened(t));
    // 2. the designed steps
    const steps = plan.plan(v, data, t);
    let output = '';
    for (let k = 0; k < steps.length; k++) {
      const s = steps[k];
      await guard();
      const mismatch = () => new Stop(STOPS.mismatch(t, k + 1, steps.length));
      if (s.do === 'unless') {
        if ((await page.count(data.targets[s.target], s.text || '')) > 0) k++;
        continue;
      }
      if (s.do === 'saved') { await untilSaved({ page, wait, ms: findMs, mismatch }); built = true; }
      else if (s.do === 'run') { await untilRun({ page, data, nodes: s.nodes, wait, ms: runMs, t }); ran = true; }
      else if (s.do === 'output') {
        for (let w = 0; !headlinesOf(output).length && w <= findMs; w += 250) { // n8n fills the panel a moment after it opens
          if (w) await wait(250);
          output = await page.text(data.targets[s.target], s.text || '');
        }
        if (!headlinesOf(output).length) continue;
      } else {
        try {
          await act({ s, data, page, guard, wait, findMs, mismatch });
        } catch (e) {
          // the workflow is there and it ran: only n8n's own panel with the result looks different, which the answer says
          if (ran && e instanceof Stop && e.kind === 'error') break;
          throw e;
        }
      }
      await say(s.say);
    }
    const text = plan.done(v, headlinesOf(output), t);
    emit({ type: 'answer', text, url: await page.url(), title: v.name });
    return { status: 'done', text };
  } catch (e) {
    if (e instanceof Stop && e.kind === 'stopped') { emit({ type: 'stopped' }); return { status: 'stopped' }; }
    if (e instanceof Stop) return fail(e.message, built && e.kind === 'run');
    if (e && e.code === 'STARKLLM_USER') { emit({ type: 'stopped' }); return { status: 'stopped' }; }
    return fail(String((e && e.message) || e));
  }
}

// n8n's sign-in (or its first set-up) instead of the editor: a sign-in form, or one of its addresses
const signedOut = (st, paths) => Boolean(st && (st.signin || paths.some((p) => st.path === p || st.path.startsWith(`${p}/`))));

async function openEditor({ base, page, ask, t, guard, wait, findMs, emit }) {
  const any = dataFiles()[Object.keys(dataFiles())[0]];
  const start = `${base}${any.paths.newWorkflow}`;
  for (let k = 0; ; k++) {
    try {
      await page.open(start);
    } catch (e) {
      if (e && (e.code === 'STARKLLM_OFFLINE' || e.code === 'STARKLLM_USER')) throw e;
      throw new Stop(STOPS.unreachable(t, base));
    }
    // n8n builds its page with its own script after the load
    let st = null;
    for (let w = 0; w < findMs; w += 250) {
      st = await page.state(any.signinForm);
      if (st && (st.version || signedOut(st, any.paths.signin))) break;
      await wait(250);
    }
    if (signedOut(st, any.paths.signin)) {
      if (k >= 2) throw new Stop(STOPS.notSignedIn(t));
      emit({ type: 'step', action: 'user', detail: '' });
      const r = await ask({ type: 'handoff', text: STOPS.signin(t), url: start });
      await guard();
      if (!r || !r.ok) throw new Stop(STOPS.notSignedIn(t));
      continue;
    }
    const data = st && dataFor(st.version);
    if (!data) throw new Stop(st && st.version ? STOPS.version(t, st.version, knownVersions()) : STOPS.noVersion(t, knownVersions()));
    // the editor itself, not only its frame
    if (!(await present(page, data.targets.canvas, '', wait, findMs))) throw new Stop(STOPS.mismatch(t, 0, 0));
    return data;
  }
}

async function present(page, target, text, wait, ms) {
  for (let w = 0; ; w += 250) {
    if ((await page.count(target, text)) > 0) return true;
    if (w >= ms) return false;
    await wait(250);
  }
}

// the one element of a target, waiting while n8n opens a panel; never one of several
async function locate(page, target, text, wait, ms, mismatch) {
  for (let w = 0; ; w += 250) {
    const r = await page.find(target, text);
    if (r && r.n) return r.n;
    if (w >= ms) throw mismatch();
    await wait(250);
  }
}

// a click or typing; once more when the page moved under it (a panel still opening), never more
async function act({ s, data, page, guard, wait, findMs, mismatch }) {
  const target = data.targets[s.target];
  if (!target) throw mismatch();
  for (let k = 0; k < 2; k++) {
    const n = await locate(page, target, s.text || '', wait, findMs, mismatch);
    let r;
    try {
      r = s.do === 'type' ? await page.type(n, s.value, Boolean(s.enter)) : await page.click(n);
    } catch (e) {
      // n8n drew the panel anew between the look and the click: nothing was clicked (webtask.js), look again
      if (!/is no longer on the page/.test(String(e && e.message))) throw e;
      r = { stopped: 'changed' };
    }
    if (r && r.refused) throw new Stop('', 'stopped');
    if (!r || !r.stopped) {
      // a typed value is read back: n8n 3.5 sometimes draws a fresh field anew after its first letter, and the rest of
      // the typing is lost ("u" instead of "urgent", real editor, 22 Dec 2026). Typed once more (the field is selected
      // first, so nothing doubles), else the step stops. A name confirmed with Enter closes its field: not read back.
      if (s.do !== 'type' || s.enter || (await page.value(target, s.text || '')) === String(s.value)) return;
      r = { stopped: 'changed' };
    }
    if (r.stopped === 'taken') await guard();
    else await wait(500);
  }
  throw mismatch();
}

// n8n 3.5 saves by itself: the address has the workflow's own id and no "?new=true" any more
async function untilSaved({ page, wait, ms, mismatch }) {
  for (let w = 0; ; w += 250) {
    const u = String(await page.url());
    if (/\/workflow\/[A-Za-z0-9_-]+(?:[/?#]|$)/.test(u) && !/\/workflow\/new\b/.test(u) && !/[?&]new=true\b/.test(u)) { await wait(1500); return; }
    if (w >= ms) throw mismatch();
    await wait(250);
  }
}

async function untilRun({ page, data, nodes, wait, ms, t }) {
  for (let w = 0; ; w += 500) {
    if ((await page.count(data.targets.nodeFailed, '')) > 0) throw new Stop(STOPS.runFailed(t), 'run');
    if ((await page.count(data.targets.nodeDone, '')) >= nodes) return;
    if (w >= ms) throw new Stop(STOPS.runSlow(t), 'run');
    await wait(500);
  }
}

module.exports = { runTutor, offerFor, cleanTutor, dataFor, dataFiles, headlinesOf };
