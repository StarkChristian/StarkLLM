// Web tasks on a page that renders like n8n (8 Dec 2026). On the n8n test PC the web task read n8n's workflow list and canvas as
// "no text, no elements", so "explain the workflow" never got anything to read, with qwen3:14b and with the 27b. With a
// live n8n 3.5 the cause was clear: right after the load the page is an empty frame, and n8n builds it with its own
// script a second later (no shadow DOM, no <canvas>). So the reader waits until the page is built (untilQuiet), reads
// the boxes and arrows of the canvas (diagram), finds the workflow cards that open with a click, and takes the names a
// screen reader would say when the text is thin. A page with nothing to read at all gets a description of a screenshot
// by a local image model, when one is on this PC.
//
// The pages are saved copies in testdata/n8n-like/, read into a small stand-in document (no browser, no n8n).
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const { PAGE_SCRIPT, untilQuiet } = require('../webtask-page');
const { runTask, buildMessages } = require('../webtask-core');

// ── a small HTML reader and stand-in document ──
const VOID = new Set(['area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr', 'path']);
const BLOCK = new Set(['DIV', 'P', 'LI', 'UL', 'H1', 'H2', 'H3', 'H4', 'MAIN', 'ASIDE', 'HEADER', 'SECTION', 'NAV', 'BODY', 'HTML']);
let order = [];
class El {
  constructor(tag, attrs = {}) {
    this.tagName = tag.toUpperCase(); this.attrs = attrs; this.kids = []; this.parentElement = null;
    this.disabled = 'disabled' in attrs; this.isContentEditable = false; this.value = attrs.value || ''; this.checked = false; this.isConnected = true;
  }
  get children() { return this.kids.filter((k) => k instanceof El); }
  get childElementCount() { return this.children.length; }
  get style() { return Object.fromEntries(String(this.attrs.style || '').split(';').map((x) => x.split(':').map((y) => y.trim())).filter((x) => x[0])); }
  get hidden() { return this.style.display === 'none' || ['HEAD', 'TITLE', 'SCRIPT', 'STYLE'].includes(this.tagName); }
  get innerText() {
    if (this.hidden) return '';
    const parts = this.kids.map((k) => (k instanceof El ? k.innerText : k));
    return parts.join(BLOCK.has(this.tagName) ? '\n' : '').replace(/[ \t]+/g, ' ').replace(/\n\s*\n+/g, '\n').trim();
  }
  get id() { return this.attrs.id || ''; }
  get type() { return this.attrs.type || (this.tagName === 'BUTTON' ? 'submit' : 'text'); }
  get maxLength() { return -1; }
  get href() { return this.attrs.href ? new URL(this.attrs.href, 'http://127.0.0.1:5678/').href : ''; }
  get src() { return this.attrs.src || ''; }
  get form() { return ['INPUT', 'BUTTON', 'SELECT', 'TEXTAREA'].includes(this.tagName) ? this.closest('form') : undefined; }
  get elements() { return this.tree().filter((x) => ['INPUT', 'BUTTON', 'SELECT', 'TEXTAREA'].includes(x.tagName)); }
  getAttribute(n) { return n in this.attrs ? String(this.attrs[n]) : null; }
  hasAttribute(n) { return n in this.attrs; }
  tree() { return this.children.flatMap((k) => [k, ...k.tree()]); }
  contains(x) { return x === this || this.tree().includes(x); }
  getElementsByTagName() { return this.tree(); }
  matches(sel) {
    return sel.split(',').some((one) => {
      const m = one.trim().match(/^([a-z0-9]*)((?:\[[^\]]+\])*)(?::not\(\[type=hidden\]\))?$/i);
      if (!m) return false;
      if (m[1] && m[1].toUpperCase() !== this.tagName) return false;
      if (/:not/.test(one) && this.attrs.type === 'hidden') return false;
      return (m[2].match(/\[[^\]]+\]/g) || []).every((a) => { const [n, v] = a.slice(1, -1).split('='); return n in this.attrs && (v === undefined || String(this.attrs[n]) === v.replace(/"/g, '')); });
    });
  }
  closest(sel) { for (let p = this; p; p = p.parentElement) if (p.matches(sel)) return p; return null; }
  querySelectorAll(sel) { return this.tree().filter((x) => x.matches(sel)); }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
  getBoundingClientRect() {
    for (let p = this; p; p = p.parentElement) if (p.hidden) return { left: 0, top: 0, width: 0, height: 0, bottom: 0, right: 0 };
    const k = order.indexOf(this);
    return { left: 10, top: 10 + (k % 30) * 20, width: 120, height: 18, bottom: 28 + (k % 30) * 20, right: 130 };
  }
  compareDocumentPosition(x) { return order.indexOf(x) > order.indexOf(this) ? 4 : 2; }
  scrollIntoView() {}
}
function parse(html) {
  const root = new El('#document');
  const stack = [root];
  const re = /<!--[\s\S]*?-->|<!DOCTYPE[^>]*>|<\/([a-zA-Z0-9]+)\s*>|<([a-zA-Z0-9]+)((?:\s+[^\s=>/]+(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+))?)*)\s*(\/?)>|([^<]+)/g;
  for (let m = re.exec(html); m; m = re.exec(html)) {
    const top = stack[stack.length - 1];
    if (m[1]) {
      // the end of an element that is open (an end tag of an empty element such as </path> closes nothing)
      const at = stack.map((x) => x.tagName).lastIndexOf(m[1].toUpperCase());
      if (at > 0) stack.length = at;
      continue;
    }
    if (m[2]) {
      const attrs = {};
      for (const a of (m[3] || '').matchAll(/([^\s=>/]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?/g)) attrs[a[1]] = (a[2] ?? a[3] ?? a[4] ?? '').replace(/&amp;/g, '&');
      const el = new El(m[2], attrs);
      el.parentElement = top === root ? null : top;
      top.kids.push(el);
      if (!m[4] && !VOID.has(m[2].toLowerCase())) stack.push(el);
      continue;
    }
    if (m[5] && m[5].trim()) top.kids.push(m[5].replace(/\s+/g, ' '));
  }
  return root.children.find((x) => x.tagName === 'HTML');
}
// the page script on a saved page; built: what the page looks like now (for a page that is built later)
function pageOf(file, address = 'http://127.0.0.1:5678/home/workflows') {
  const window = { innerHeight: 860, innerWidth: 1180, scrollY: 0, addEventListener() {} };
  const doc = {};
  const show = (html) => {
    order = [html, ...html.tree()];
    Object.assign(doc, { documentElement: Object.assign(html, { scrollHeight: 700 }), body: html.querySelector('body'), title: (html.querySelector('title') || { innerText: '' }).kids.join(''), readyState: 'complete' });
  };
  show(parse(fs.readFileSync(path.join(__dirname, '..', 'testdata', 'n8n-like', file), 'utf8')));
  Object.assign(doc, { querySelector: (s) => doc.documentElement.querySelector(s), querySelectorAll: (s) => doc.documentElement.querySelectorAll(s), getElementById: () => null });
  window.getComputedStyle = (el) => ({ visibility: 'visible', display: el.style.display || 'block', opacity: '1', position: 'static', cursor: el.closest('[style]') && el.closest('[style]').style.cursor || 'auto', fontSize: '14px', color: 'rgb(0, 0, 0)' });
  // eslint-disable-next-line no-new-func
  new Function('window', 'document', 'location', 'CSS', 'Node', 'URL', PAGE_SCRIPT)(window, doc, new URL(address), { escape: (x) => x }, { DOCUMENT_POSITION_FOLLOWING: 4 }, URL);
  const page = window.__starkllm;
  page.build = (next) => show(parse(fs.readFileSync(path.join(__dirname, '..', 'testdata', 'n8n-like', next), 'utf8')));
  return page;
}

// ── 1. Reading before the page is built ──

test('before n8n has built its page there is nothing to read: the empty frame the test PC saw', () => {
  const page = pageOf('before-load.html');
  const snap = page.snapshot();
  assert.strictEqual(snap.text, '');
  assert.deepStrictEqual(snap.elements, []);
  const q = page.quiet();
  assert.strictEqual(q.text, 0);
  assert.strictEqual(q.elements, 0);
});

test('the reader waits until the page is built, and then reads the whole list', async () => {
  const page = pageOf('before-load.html');
  let looks = 0;
  let clock = 0;
  // the app builds its page after the third look, as n8n did about a second after the load
  const probe = async () => { if (++looks === 3) page.build('list.html'); return page.quiet(); };
  const q = await untilQuiet(probe, { sleep: async (ms) => { clock += ms; }, now: () => clock });
  assert.strictEqual(q.quiet, true);
  assert.strictEqual(q.looks, 5, 'built at the third look, the same at the fourth and fifth');
  assert.ok(clock <= 1000);
  const snap = page.snapshot();
  assert.match(snap.text, /daily news to Telegram/);
  assert.ok(snap.elements.some((e) => e.label === 'Create workflow'));
});

test('a page that stays empty is read as it is after the time limit, without waiting for ever', async () => {
  const page = pageOf('before-load.html');
  let clock = 0;
  const q = await untilQuiet(() => page.quiet(), { max: 6000, sleep: async (ms) => { clock += ms; }, now: () => clock });
  assert.strictEqual(q.quiet, false);
  assert.ok(clock >= 6000 && clock < 6500);
  // a page that cannot say how far it is (no answer, an error) is read at once: waiting would not help
  clock = 0;
  const none = await untilQuiet(async () => { throw new Error('the page did not answer'); }, { max: 1000, sleep: async (ms) => { clock += ms; }, now: () => clock });
  assert.deepStrictEqual([none.quiet, none.looks, clock], [false, 1, 0]);
  const silent = await untilQuiet(async () => null, { sleep: async (ms) => { clock += ms; }, now: () => clock });
  assert.deepStrictEqual([silent.quiet, silent.looks, clock], [false, 1, 0]);
});

test('a workflow opened from the list: the moment with only its header is not taken for the built page', async () => {
  // measured with n8n 3.5 (8 Dec 2026), every 100 ms after the click on the card; here every look is one of them
  const steps = [[239, 37, 15], [239, 37, 15], [534, 149, 44], [580, 149, 49], [580, 149, 49], [580, 149, 49]];
  let k = 0;
  let clock = 0;
  const probe = async () => { const [size, text, elements] = steps[Math.min(k++, steps.length - 1)]; return { size, text, elements, busy: false, ready: 'complete' }; };
  const q = await untilQuiet(probe, { sleep: async (ms) => { clock += ms; }, now: () => clock });
  assert.strictEqual(q.quiet, true);
  assert.deepStrictEqual([q.text, q.elements], [149, 49], 'the canvas, not the header alone');
});

test('a workflow whose canvas is still loading: the spinner holds the reading back until the canvas is there', async () => {
  const page = pageOf('canvas-loading.html', 'http://127.0.0.1:5678/workflow/AbC123');
  const loading = page.quiet();
  assert.strictEqual(loading.busy, true, 'the spinner on view says: still loading');
  assert.ok(loading.text > 0 && loading.elements > 0, 'the tabs are there already: without the spinner this would look built');
  // the spinner stays for six looks (1.5 s), then the canvas is there
  let looks = 0;
  let clock = 0;
  const q = await untilQuiet(async () => { if (++looks === 7) page.build('canvas.html'); return page.quiet(); }, { sleep: async (ms) => { clock += ms; }, now: () => clock });
  assert.strictEqual(q.quiet, true);
  assert.ok(q.looks >= 9);
  assert.deepStrictEqual(page.snapshot().diagram.arrows, ['Schedule Trigger -> RSS Read', 'RSS Read -> Telegram']);
  // a spinner that is not on view is no reason to wait
  assert.strictEqual(pageOf('canvas.html').quiet().busy, false);
});

test('a page that says it is busy is not read yet', async () => {
  let k = 0;
  let clock = 0;
  const probe = async () => ({ size: 50, text: 20, elements: 2, busy: ++k < 4, ready: 'complete' });
  const q = await untilQuiet(probe, { sleep: async (ms) => { clock += ms; }, now: () => clock });
  assert.strictEqual(q.quiet, true);
  assert.ok(q.looks >= 4);
});

// ── 2. The list ──

test('the workflow list: its text, its buttons, and the workflow card that opens with a click', () => {
  const snap = pageOf('list.html').snapshot();
  assert.match(snap.text, /Overview/);
  assert.match(snap.text, /daily news to Telegram/);
  const labels = snap.elements.map((e) => e.label);
  for (const l of ['Create workflow', 'Add new item', 'Overview', 'Workflows', 'Search']) assert.ok(labels.includes(l), l);
  // the card is a <div> with the name as its heading: it is an element now, named by its heading
  const card = snap.elements.find((e) => e.label === 'daily news to Telegram');
  assert.ok(card, 'the card is an element');
  assert.strictEqual(card.role, 'button');
  // "Time saved" of the overview stands alone, and is not "Saved"
  assert.ok(snap.shortTexts.includes('Time saved'));
  assert.ok(!snap.shortTexts.includes('Saved'));
});

// ── 3. The canvas ──

test('the canvas: the boxes by their names and the arrows between them, in order', () => {
  const snap = pageOf('canvas.html', 'http://127.0.0.1:5678/workflow/AbC123').snapshot();
  assert.deepStrictEqual(snap.diagram, { boxes: ['Schedule Trigger', 'RSS Read', 'Telegram'], arrows: ['Schedule Trigger -> RSS Read', 'RSS Read -> Telegram'] });
  assert.match(snap.text, /Schedule Trigger/);
  // the boxes and arrows are read as the diagram, not again as names; the hidden help text is not read
  assert.doesNotMatch(snap.text, /Edge from/);
  assert.doesNotMatch(snap.text, /Press enter or space/);
  const labels = snap.elements.map((e) => e.label);
  for (const l of ['Publish', 'Execute workflow', 'Execute step', 'Zoom to Fit']) assert.ok(labels.includes(l), l);
});

test('the model gets the boxes and arrows of the canvas inside the page frame', () => {
  const snap = pageOf('canvas.html', 'http://127.0.0.1:5678/workflow/AbC123').snapshot();
  const messages = buildMessages({ task: 'Explain the workflow', snap, history: [] });
  const page = messages.map((m) => String(m.content || '')).join('\n');
  assert.match(page, /Diagram, boxes: Schedule Trigger; RSS Read; Telegram/);
  assert.match(page, /Diagram, arrows: Schedule Trigger -> RSS Read; RSS Read -> Telegram/);
  const frame = /<(untrusted_web_page_text_\w+)>([\s\S]*?)<\/\1>/.exec(page);
  assert.ok(frame, 'the page is framed');
  assert.match(frame[2], /Diagram, arrows/, 'what the page says stays inside the frame of untrusted page text');
});

test('"explain the workflow" on the n8n-like canvas gets the steps to explain (the read task that failed on the test PC)', async () => {
  const page = pageOf('canvas.html', 'http://127.0.0.1:5678/workflow/AbC123');
  const seen = [];
  const browser = {
    hasPage: () => true, address: () => 'http://127.0.0.1:5678/workflow/AbC123',
    async snapshot() { return page.snapshot(); }, async read() { return page.read(); },
  };
  const llm = async (messages) => { seen.push(messages); return { tool_calls: [{ function: { name: 'finish', arguments: { answer: 'Schedule Trigger, then RSS Read, then Telegram.' } } }] }; };
  const r = await runTask({ task: "Explain the workflow 'daily news to Telegram'", browser, llm, ask: async () => ({ ok: false }) });
  assert.strictEqual(r.status, 'done');
  const shown = seen[0].map((m) => String(m.content || '')).join('\n');
  assert.match(shown, /Schedule Trigger -> RSS Read; RSS Read -> Telegram/);
  assert.doesNotMatch(shown, /\(no text\)/);
});

test('a page of icons and pictures with names: the names stand in for the thin text', () => {
  const page = pageOf('icons-only.html', 'http://127.0.0.1:5678/status');
  const snap = page.snapshot();
  assert.strictEqual(snap.text, '(Named parts: Server status: all green; Runs per day, last 7 days; 3 workflows active)');
  assert.match(page.read(), /Runs per day, last 7 days/);
  // the button is an element with its name, not a named part; a hidden part is not read
  assert.deepStrictEqual(snap.elements.map((e) => e.label), ['Refresh']);
  assert.doesNotMatch(snap.text, /Refresh|Hidden helper/);
});

// ── 4. Nothing to read at all: a description of a screenshot ──

test('a page with nothing to read: a local image model describes a screenshot, once per address', async () => {
  const page = pageOf('before-load.html', 'http://127.0.0.1:5678/workflow/AbC123');
  const seen = [];
  let pictures = 0;
  const browser = {
    hasPage: () => true, address: () => 'http://127.0.0.1:5678/workflow/AbC123',
    async snapshot() { return page.snapshot(); }, async read() { return page.read(); }, async scroll() {},
    async describe() { pictures++; return 'A canvas with three boxes: Schedule Trigger, RSS Read, Telegram, joined by arrows.'; },
  };
  const calls = [['scroll', { direction: 'down' }], ['finish', { answer: 'Three steps.' }]];
  const llm = async (messages) => { seen.push(messages); const c = calls.shift(); return { tool_calls: [{ function: { name: c[0], arguments: c[1] } }] }; };
  const r = await runTask({ task: 'Explain the workflow', browser, llm, ask: async () => ({ ok: false }) });
  assert.strictEqual(r.status, 'done');
  assert.strictEqual(pictures, 1, 'one picture for the address, not one per step');
  const shown = seen[0].map((m) => String(m.content || '')).join('\n');
  assert.match(shown, /A local image model describes a screenshot of it:\) A canvas with three boxes/);
  // without an image model (none on this PC) the page stays as it is
  const plain = await runTask({ task: 'Explain the workflow', browser: { ...browser, async describe() { return ''; } }, llm: async () => ({ tool_calls: [{ function: { name: 'finish', arguments: { answer: 'Nothing to read.' } } }] }), ask: async () => ({ ok: false }) });
  assert.strictEqual(plain.status, 'done');
});
