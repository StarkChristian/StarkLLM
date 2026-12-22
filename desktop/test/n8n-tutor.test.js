// The n8n tutor (docs/n8n-tutor.md): StarkLLM builds a workflow in front of the user in the normal n8n editor, with
// designed steps at the places the data file of the n8n version names. Here the real runner (n8n-tutor-core.js), the
// real plan (n8n-tutor-plans.js), the real data file (n8n-tutor/n8n-3.5.json) and the real page script
// (n8n-tutor-page.js) drive a stand-in of n8n 3.5's editor (testdata/fake-n8n-editor.js). The same plan ran against a
// real n8n 3.5.4 with tools/n8n-tutor-try.js.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { runTutor, offerFor, cleanTutor, dataFor, headlinesOf } = require('../n8n-tutor-core');
const { createEditor } = require('../testdata/fake-n8n-editor');
const { PAGE_SCRIPT } = require('../webtask-page');

const BASE = 'http://127.0.0.1:5678';
const NEWS = { template: 'news_text', values: { time: '07:00', url: 'https://www.tagesschau.de/xml/rss2/', name: 'Morgennachrichten' }, base: BASE };
const run = (editor, extra = {}) => {
  const events = [];
  const asked = [];
  const result = runTutor({ tutor: NEWS, localTool: BASE, page: editor.page, emit: (e) => events.push(e), ask: async (q) => { asked.push(q); return { ok: false }; }, wait: async () => {}, pace: 0, findMs: 1000, runMs: 2000, ...extra });
  return result.then((r) => ({ r, events, asked, says: events.filter((e) => e.type === 'step' && e.action === 'tutor').map((e) => e.detail) }));
};

test('the morning news is built in the editor step by step, saved, run once, never published', async () => {
  const ed = createEditor();
  const { r, events, says } = await run(ed, { lang: 'en' });
  assert.equal(r.status, 'done', JSON.stringify(events.slice(-2)));
  const s = ed.state;
  assert.deepEqual(s.nodes.map((n) => n.name), ['Schedule Trigger', 'RSS Read', 'Aggregate']);
  assert.equal(s.nodes[0].hour, 7);
  assert.equal(s.nodes[0].minute, 0);
  assert.equal(s.nodes[1].url, 'https://www.tagesschau.de/xml/rss2/');
  assert.equal(s.nodes[2].field, 'title');
  assert.equal(s.name, 'Morgennachrichten');
  assert.equal(s.executed, 'ok');
  assert.equal(s.published, false, 'switching on stays the user\'s');
  assert.ok(!s.clicks.includes('workflow-open-publish-modal-button'));
  assert.equal(s.clicks.filter((c) => c === 'execute-workflow-button').length, 1, 'run once, not more');
  assert.deepEqual(s.opened, [`${BASE}/workflow/new`]);
  // one plain sentence per meaningful step, and the headlines in the answer
  assert.ok(says.length >= 10, says.join('\n'));
  assert.match(says[0], /editor of your n8n/);
  assert.ok(says.some((x) => /“7am”/.test(x)));
  assert.ok(says.some((x) => x.includes('https://www.tagesschau.de/xml/rss2/')));
  const answer = events.find((e) => e.type === 'answer');
  assert.match(answer.text, /“Morgennachrichten”.*not switched on/s);
  assert.match(answer.text, /- First headline\n- Second headline/);
});

test('a time with minutes sets the minute too; the chat language is the card\'s', async () => {
  const ed = createEditor();
  const { r, says, events } = await run(ed, { tutor: { ...NEWS, values: { ...NEWS.values, time: '18:30', name: '' } }, lang: 'de' });
  assert.equal(r.status, 'done');
  assert.equal(ed.state.nodes[0].hour, 18);
  assert.equal(ed.state.nodes[0].minute, 30);
  assert.equal(ed.state.name, 'Nachrichten des Tages', 'a name in the chat language when none was given');
  assert.match(says[0], /Editor/);
  assert.match(events.find((e) => e.type === 'answer').text, /nicht eingeschaltet/);
});

test('n8n\'s sign-in is the user\'s: a hand-off, then the steps go on; StarkLLM types no password', async () => {
  const ed = createEditor({ signedIn: false });
  const { r, asked } = await run(ed, { ask: async (q) => { if (q.type === 'handoff') ed.signIn(); return { ok: true }; } });
  assert.equal(r.status, 'done');
  assert.deepEqual(ed.state.opened, [`${BASE}/workflow/new`, `${BASE}/workflow/new`]);
  assert.ok(!ed.state.typed.some(([id]) => /password|email|auth/i.test(id)));
  void asked;
  // the user does not sign in: an honest stop, nothing clicked
  const ed2 = createEditor({ signedIn: false });
  const r2 = await run(ed2);
  assert.equal(r2.r.status, 'error');
  assert.equal(r2.asked[0].type, 'handoff');
  assert.match(r2.r.text, /never types your n8n password/);
  assert.deepEqual(ed2.state.clicks, []);
});

test('another n8n version: the tutor stops before any click and offers the background creation', async () => {
  const ed = createEditor({ version: '3.6.0' });
  const { r } = await run(ed);
  assert.equal(r.status, 'error');
  assert.match(r.text, /version 3\.6\.0.*n8n 3\.5.*Create it in the background/s);
  assert.deepEqual(ed.state.clicks, []);
  assert.deepEqual(ed.state.typed, []);
});

test('an element that is not where the data file says: an honest stop at that step, no guessed click', async () => {
  const ed = createEditor({ hourId: 'parameter-input-hourOfDay' });
  const { r } = await run(ed);
  assert.equal(r.status, 'error');
  assert.match(r.text, /stopped at step 6 of \d+: the n8n editor does not look as expected.*Create it in the background/s);
  assert.deepEqual(ed.state.clicks, ['inline-edit-preview', 'canvas-plus-button', 'node-creator-node-item'], 'nothing after the step that did not match');
});

test('two elements that both fit are not a choice: the tutor stops', async () => {
  const ed = createEditor();
  const page = { ...ed.page, find: async (target, text) => (target.id === 'canvas-plus-button' ? { many: 2 } : ed.page.find(target, text)) };
  const { r } = await run({ ...ed, page });
  assert.equal(r.status, 'error');
  assert.match(r.text, /stopped at step 3/);
});

test('a field that kept only the first letter is typed once more; a field that never takes the value stops the tutor', async () => {
  // real n8n 3.5.4, 22 Dec 2026: a fresh parameter field was drawn anew after the first letter ("u" instead of "urgent")
  const firstLetterOnly = (ed, times) => {
    let left = times;
    return { ...ed.page, type: async (n, value, enter) => ed.page.type(n, String(value).startsWith('https://') && left-- > 0 ? String(value).slice(0, 1) : value, enter) };
  };
  const once = createEditor();
  const a = await run({ ...once, page: firstLetterOnly(once, 1) });
  assert.equal(a.r.status, 'done', a.r.text);
  assert.equal(once.state.nodes[1].url, NEWS.values.url);
  assert.equal(once.state.typed.filter(([id]) => id === 'parameter-input-url').length, 2, 'typed once more, not more');
  const always = createEditor();
  const b = await run({ ...always, page: firstLetterOnly(always, 99) });
  assert.equal(b.r.status, 'error');
  assert.match(b.r.text, /stopped at step 1[0-9] of/);
  assert.equal(always.state.executed, '', 'nothing is run with a wrong value');
});

test('a run that fails in n8n is said as it is; the workflow stays saved and off', async () => {
  const ed = createEditor({ feedWorks: false });
  const { r, events } = await run(ed);
  assert.equal(r.status, 'error');
  assert.match(r.text, /run did not work/);
  assert.equal(events.at(-1).built, true, 'the workflow is in n8n: the card does not offer to create it again');
  assert.equal(ed.state.published, false);
});

test('after the run only the result panel looks different: the workflow is done, nothing is offered a second time', async () => {
  const ed = createEditor();
  const page = { ...ed.page, find: async (target, text) => (target.id === 'logs-overview-header' ? { missing: true } : ed.page.find(target, text)) };
  const { r, events } = await run({ ...ed, page });
  assert.equal(r.status, 'done');
  assert.match(events.at(-1).text, /under “Logs”/);
  const before = await run(createEditor({ hourId: 'x' }));
  assert.ok(!before.events.at(-1).built, 'a stop before it is built still offers the background');
});

test('the result panel fills a moment after it opens: the tutor waits for the headlines', async () => {
  const ed = createEditor();
  let looks = 0;
  const page = { ...ed.page, text: async (target, text) => (target.id === 'log-details-output' && looks++ < 2 ? '' : ed.page.text(target, text)) };
  const { events } = await run({ ...ed, page });
  assert.match(events.at(-1).text, /- First headline/);
});

test('an element that n8n drew anew under the click is looked for once more; "Take over" counts until the click', async () => {
  const ed = createEditor();
  let lost = 0;
  const page = { ...ed.page, click: async (n) => { if (!lost++) throw new Error('the element is no longer on the page'); return ed.page.click(n); } };
  assert.equal((await run({ ...ed, page })).r.status, 'done');
  const { pageOf } = require('../n8n-tutor');
  const signal = { stopped: false, paused: false };
  const seen = [];
  const p = pageOf({ look: async () => null, signal, browser: { click: async (n, acts) => seen.push(acts.stop()), type: async (n, v, enter, acts) => seen.push(acts.stop()) } });
  await p.click(1);
  signal.paused = true;
  await p.click(1);
  await p.type(1, 'x');
  assert.deepEqual(seen, [false, true, true]);
});

test('Stop ends the tutor at the next step; "Take over" waits for "Hand back"', async () => {
  const ed = createEditor();
  const signal = { stopped: false, paused: false };
  const page = { ...ed.page, click: async (n) => { const r = await ed.page.click(n); if (ed.state.clicks.length === 4) signal.stopped = true; return r; } };
  const { r, events } = await run({ ...ed, page }, { signal });
  assert.equal(r.status, 'stopped');
  assert.equal(events.at(-1).type, 'stopped');
  assert.equal(ed.state.clicks.length, 4);
  // paused: nothing happens until resumed
  const ed2 = createEditor();
  let resumed = 0;
  const signal2 = { stopped: false, paused: true, untilResumed: async () => { resumed++; signal2.paused = false; } };
  const r2 = await run(ed2, { signal: signal2 });
  assert.equal(r2.r.status, 'done');
  assert.equal(resumed, 1);
});

test('only at the n8n address the user allowed; values that do not fit are not used', async () => {
  const ed = createEditor();
  const { r } = await run(ed, { localTool: '' });
  assert.match(r.text, /^The address http:\/\/127\.0\.0\.1:5678 of this PC is blocked and was not opened\.$/);
  assert.deepEqual(ed.state.opened, []);
  for (const values of [{ time: '7:00', url: NEWS.values.url }, { time: '07:00', url: 'javascript:alert(1)' }, { time: '25:00', url: NEWS.values.url }, { time: '07:00', url: 'https://a b' }]) {
    assert.equal(cleanTutor({ template: 'news_text', values }), null, JSON.stringify(values));
  }
  assert.equal(cleanTutor({ template: 'mail_everyone', values: NEWS.values }), null);
  const odd = await run(createEditor(), { tutor: { ...NEWS, template: 'other' } });
  assert.match(odd.r.text, /cannot show this workflow/);
});

test('the offer: the same planning as the background creation; only what the tutor has designed steps for', () => {
  const asked = 'Erstelle mir einen n8n-Workflow, der jeden Morgen um 7 Uhr die Schlagzeilen der Tagesschau zeigt';
  assert.deepEqual({ ...offerFor({ template: 'schedule_rss_text', fields: {} }, asked) }, { template: 'news_text', values: { time: '07:00', url: 'https://www.tagesschau.de/xml/rss2/', name: '' } });
  assert.equal(offerFor({ template: 'schedule_rss_text', fields: { time: '18:30', url: 'BBC' }, name: 'Abend' }, '').values.time, '18:30');
  assert.equal(offerFor({ template: 'schedule_rss_text', fields: { time: '18:30', url: 'BBC' }, name: 'Abend' }, '').values.name, 'Abend');
  // a mail, a file, a call of an address: no designed steps (yet), the card runs as before
  assert.equal(offerFor({ template: 'schedule_rss_email', fields: { time: '07:00', url: 'Tagesschau', to: 'me@example.org' } }, 'per E-Mail an me@example.org'), null);
  assert.equal(offerFor({ template: 'daily_call_url', fields: { time: '08:00', url: 'https://example.org/' } }, ''), null);
  // a missing value is asked in the chat first (n8n-fill.js), not guessed
  assert.equal(offerFor({ template: 'schedule_rss_text', fields: {} }, 'Zeig mir Nachrichten'), null);
});

test('the data file: every target of every plan is in it; versions by major.minor', () => {
  const data = dataFor('3.5.4');
  assert.ok(data);
  assert.equal(dataFor('3.5.0'), data);
  assert.equal(dataFor('3.6.0'), null);
  assert.equal(dataFor(''), null);
  const { PLANS } = require('../n8n-tutor-plans');
  const t = (x) => x;
  for (const time of ['07:00', '18:30']) {
    for (const s of PLANS.news_text.plan({ time, url: 'https://x.example/rss', name: 'n' }, data, t)) {
      if (s.target) assert.ok(data.targets[s.target], `${s.target} is in the data file`);
    }
  }
  for (const [name, target] of Object.entries(data.targets)) assert.match(target.id, /^[a-zA-Z0-9-]+$/, name);
  assert.equal(data.hours.length, 24);
});

test('the headlines as n8n shows them in its output', () => {
  assert.deepEqual(headlinesOf('OUTPUT\n1 item\ntitle\n\t\n0:Erste Meldung\n1: Zweite Meldung\nx'), ['Erste Meldung', 'Zweite Meldung']);
  assert.deepEqual(headlinesOf(''), []);
});

test('the web task\'s page script numbers an element that the tutor found, for the same click as any other', () => {
  const clicked = [];
  const el = { click: () => clicked.push(1), isConnected: true };
  const window = { addEventListener() {} };
  vm.runInNewContext(`${PAGE_SCRIPT}\nconst n = window.__starkllmNumber(el); window.__starkllm.clickHere(n); globalThis.n = n;`, { window, el, document: {}, globalThis: {} });
  assert.deepEqual(clicked, [1]);
});

test('the app starts the tutor in place of the AI loop, in the task\'s own tab, without a model', () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'webtask.js'), 'utf8');
  assert.match(src, /\(opts\.tutor \? require\('\.\/n8n-tutor'\)\.run : runTask\)\(\{ task, language, browser: line\.watch\(electronBrowser\(null, signal\)\), tutor: opts\.tutor, look: \(code\) => inPage\(taskPage\(\), code\)/);
  assert.match(src, /if \(!model && !opts\.tutor\) return \{ error: 'no-model' \}/);
  const tutor = fs.readFileSync(path.join(__dirname, '..', 'n8n-tutor.js'), 'utf8');
  assert.match(tutor, /localFor\(`\$\{base\}\/`\)/, 'an offer only for the n8n address the user allowed');
});
