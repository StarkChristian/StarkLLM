// Web tasks: the owner's live demo on the MSI (17 Dec 2026, signed dd90bedf). D3 the confirmed booking went through,
// but the step said "the element is no longer on the page" and the answer began with "nothing was sent"; D2 the
// confirm card named "14:30 frei" without the day; D4 the task window was not seen. Fake pages and a scripted model.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { runTask } = require('../webtask-core');
const dates = require('../webtask-dates');
const browserCore = require('../browser-core');

const AT = Date.UTC(2026, 11, 16, 17, 5); // Wednesday 16 Dec 2026, 18:05 in Berlin
const ZONE = 'Europe/Berlin';

function fakeSite(pages, start) {
  let at = start;
  const did = [];
  return {
    did,
    hasPage: () => Boolean(at),
    address: () => at,
    async open(url) { did.push(`open ${url}`); at = url; },
    async snapshot() {
      const p = pages[at];
      return { url: at, title: p.title, text: p.text || '', shortTexts: [], more: false, elements: p.elements.map((e) => ({ ...e })) };
    },
    async click(i, acts = {}) {
      const el = pages[at].elements.find((e) => e.i === i);
      const bad = acts.verify ? acts.verify({ ...el }) : null;
      if (bad) return { stopped: bad.stop, now: bad.now };
      did.push(`click ${i}`);
      if (el.go) { if (pages[el.go].empties) pages[el.go].elements.forEach((e) => delete e.value); at = el.go; }
      return {};
    },
    async focusInfo(i) { const el = pages[at].elements.find((e) => e.i === i); return { kind: el.kind || '', label: el.label }; },
    // a field keeps what is typed; a time picker's field does not, but the page around it changes (W10)
    async type(i, text, enter) {
      did.push(`type ${i} ${text}${enter ? ' ENTER' : ''}`);
      const el = pages[at].elements.find((e) => e.i === i);
      if (el.keeps === false) at = pages[at].after || at; else el.value = text;
      return {};
    },
    async select(i, option) { did.push(`select ${i} ${option}`); return { chosen: option }; },
    async scroll() {},
    async back() {},
    async read() { return pages[at].text || ''; },
  };
}
function script(...calls) {
  const seen = [];
  const llm = async (messages) => {
    seen.push(messages);
    const c = calls.shift();
    if (!c) return { tool_calls: [{ function: { name: 'finish', arguments: { answer: 'Done.' } } }] };
    return { tool_calls: [{ function: { name: c[0], arguments: c[1] || {} } }] };
  };
  llm.seen = seen;
  return llm;
}

const P = 'http://praxis.example/termin?slot=2026-12-22T14:30';
const OK = 'http://praxis.example/bestaetigt';
const praxis = () => ({
  [P]: { title: 'Termin buchen', text: 'Termin buchen', elements: [{ i: 1, role: 'button', label: '14:30 frei' }, { i: 3, role: 'button', label: 'Termin verbindlich buchen', form: true, submits: true, post: true }] },
  [OK]: { title: 'Termin best\u00e4tigt', text: 'Vielen Dank! Termin best\u00e4tigt, Buchungsnummer B-26632.', elements: [] },
});

test('D3: a confirmed send whose page went on while the click was checked counts as sent: no "did not work", no "nothing was sent", one click', async () => {
  const pages = praxis();
  const browser = fakeSite(pages, P);
  let clicks = 0;
  const plain = browser.click.bind(browser);
  browser.click = async (i, acts) => {
    if (i !== 3) return plain(i, acts);
    clicks++;
    browser.did.push('click 3');
    // the page leaves while the click is checked (el.click() on a submit button)
    await new Promise((r) => setTimeout(r, 20));
    pages.__at = OK;
    throw new Error('the element is no longer on the page');
  };
  const at = browser.address;
  browser.address = () => pages.__at || at();
  const snapshot = browser.snapshot;
  browser.snapshot = async (...x) => (pages.__at ? { url: OK, title: pages[OK].title, text: pages[OK].text, shortTexts: [], more: false, elements: [] } : snapshot(...x));
  const llm = script(['click', { element: 1 }], ['click', { element: 3 }], ['finish', { answer: 'Termin best\u00e4tigt, Buchungsnummer B-26632.' }]);
  const events = [];
  const asked = [];
  // the owner said yes about 50 s after the card came: here 60 ms
  const r = await runTask({ task: 'Buchen Sie einen Termin am Dienstag um 14:30 bei praxis.example.', language: 'German', browser, llm, now: () => AT, timeZone: ZONE,
    emit: (e) => events.push(e), ask: async (q) => { asked.push(q); await new Promise((res) => setTimeout(res, 60)); return { ok: true }; } });
  assert.equal(clicks, 1, 'the send is pressed once');
  assert.deepEqual(events.filter((e) => e.type === 'step' && e.action === 'problem'), []);
  assert.equal(r.status, 'done');
  assert.doesNotMatch(String(r.answer), /NOT|nicht gesendet|keine Schaltfl\u00e4che/);
  assert.match(String(r.answer), /B-26632/);
  // D2: the card names the day from the address
  assert.match(asked.find((q) => q.type === 'confirm').text, /^Termin verbindlich buchen: Dienstag, 22\.12\.2026 \u00b7 14:30/);
});

test('D3: the real browser counts a page that went on after the in-page click as clicked, and never clicks twice', () => {
  const main = fs.readFileSync(path.join(__dirname, '..', 'webtask.js'), 'utf8').replace(/\r\n/g, '\n'); // a Windows checkout has CRLF
  assert.match(main, /async function clickedInPage\(wc, i, before\) \{\n  if \(await inPage\(wc, `window\.__starkllm\.clickHere\(\$\{Number\(i\)\}\)`\)\.catch\(\(\) => false\)\) return true;\n  await sleep\(300\);\n  return !wc\.isDestroyed\(\) && \(wc\.getURL\(\) !== before \|\| wc\.isLoading\(\)\);/);
  assert.equal((main.match(/clickedInPage\(wc, i, before\)/g) || []).length, 3, 'both in-page clicks use it');
});

test('D2: the day of a confirm card from the address, in the task language; a card that names a day stays', () => {
  const T = dates.dayIn(AT, ZONE);
  assert.deepEqual(dates.withDay(['14:30 frei'], 'http://127.0.0.1:8602/buchen?slot=2026-12-22T14%3A30', 'German', T), ['Dienstag, 22.12.2026', '14:30 frei']);
  assert.deepEqual(dates.withDay(['Donnerstag, 24.12.2026 10:00'], 'http://x/?slot=2026-12-22', 'German', T), ['Donnerstag, 24.12.2026 10:00']);
  assert.deepEqual(dates.withDay(['14:30'], 'http://x/termin', 'German', T), ['14:30']);
  assert.match(dates.withDay(['14:30'], 'http://x/?d=2026-12-22', 'English', T)[0], /Tuesday/);
});

test('D4: the task window goes to the right part of the chat display, comes forward without the focus, and stays minimised when the user minimised it', () => {
  assert.deepEqual(browserCore.taskWindowBounds({ x: 0, y: 0, width: 1920, height: 1040 }), { x: 960, y: 0, width: 960, height: 1040 });
  assert.deepEqual(browserCore.taskWindowBounds({ x: 1920, y: 0, width: 1366, height: 728 }), { x: 1920 + 1366 - 760, y: 0, width: 760, height: 728 });
  assert.deepEqual(browserCore.taskWindowBounds({ x: 0, y: 0, width: 700, height: 500 }), { x: 0, y: 0, width: 700, height: 500 });
  const main = fs.readFileSync(path.join(__dirname, '..', 'webtask.js'), 'utf8').replace(/\r\n/g, '\n'); // a Windows checkout has CRLF
  assert.match(main, /if \(win\.isMinimized\(\) \|\| !win\.isVisible\(\)\) win\.showInactive\(\);\n  win\.moveTop\(\);/);
  assert.match(main, /win\.on\('minimize', \(\) => \{ if \(current && !current\.scheduled\) userHid = true; \}\);/);
  assert.match(main, /if \(!current\.shown\) \{ current\.shown = true; presentTask\(\); \}/);
  assert.match(main, /else presentTask\(\); \/\/ a card: seen, not focused/);
  assert.match(main, /show: false, \/\/ shown by the caller/);
  assert.doesNotMatch(main.slice(main.indexOf('function presentTask'), main.indexOf('function openWindow')), /\.focus\(\)/);
});
