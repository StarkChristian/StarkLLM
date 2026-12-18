// Web tasks: MSI 17 Dec on a0d5ee4c/02e54ed2. zh W13 a passkey dialog of Windows from the sign-in page of amazon.de;
// en W05 the model asked in words for a box the user had declined to tick; en W01 the same slot question four times.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Module = require('node:module');
const { runTask } = require('../webtask-core');
const checks = require('../webtask-checks');
const { withoutPasskeys, POLICY } = require('../webtask-passkey');

const AT = Date.UTC(2026, 11, 16, 17, 5);
const ZONE = 'Europe/Berlin';
const source = (name) => fs.readFileSync(path.join(__dirname, '..', name), 'utf8').replace(/\r\n/g, '\n');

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
      return { url: at, title: p.title, text: p.text || '', scroll: p.scroll || 0, shortTexts: [], more: false, elements: p.elements.map((e) => ({ ...e })) };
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
      if (el.throws) throw new Error('the field did not take the value');
      if (el.keeps === false) at = pages[at].after || at; else el.value = text;
      return {};
    },
    async select(i, option) { did.push(`select ${i} ${option}`); return { chosen: option }; },
    async scroll() { pages[at].scroll = (pages[at].scroll || 0) + 600; }, // the position moves, the page shows nothing new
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

// ── zh W13: passkeys ──
function loadPreload() {
  const ran = [];
  const load = Module._load;
  Module._load = function (name, ...rest) { return name === 'electron' ? { contextBridge: { executeInMainWorld: (x) => ran.push(x.func) } } : load.call(this, name, ...rest); };
  try {
    delete require.cache[require.resolve('../webtask-page-preload')];
    return { ...require('../webtask-page-preload'), ran };
  } finally { Module._load = load; }
}

test('W13: in a task page the passkey calls answer "not allowed" at once, before the page runs, and the page is marked', async () => {
  const { noPasskeys, ran } = loadPreload();
  assert.equal(ran.length, 1, 'run in the page\'s own world by the preload');
  assert.equal(ran[0], noPasskeys);
  const marks = {};
  class CredentialsContainer { get() { return Promise.resolve('the system dialog'); } create() { return Promise.resolve('the system dialog'); } store() { return Promise.resolve(); } }
  const PublicKeyCredential = { isUserVerifyingPlatformAuthenticatorAvailable: () => Promise.resolve(true), isConditionalMediationAvailable: () => Promise.resolve(true) };
  const saved = { window: global.window, document: global.document, navigator: Object.getOwnPropertyDescriptor(global, 'navigator') };
  global.window = { CredentialsContainer, PublicKeyCredential };
  global.document = { documentElement: { setAttribute: (k, v) => { marks[k] = v; } } };
  Object.defineProperty(global, 'navigator', { value: { credentials: new CredentialsContainer() }, configurable: true });
  try {
    noPasskeys();
    for (const call of ['get', 'create']) {
      await assert.rejects(navigator.credentials[call]({ publicKey: { challenge: new Uint8Array(8) } }), (e) => e.name === 'NotAllowedError');
    }
    await assert.rejects(navigator.credentials.get({ mediation: 'conditional', publicKey: {} }), (e) => e.name === 'NotAllowedError');
    assert.equal(marks['data-starkllm-passkey'], '1');
    assert.equal(await PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable(), false);
    assert.equal(await PublicKeyCredential.isConditionalMediationAvailable(), false);
    // the page cannot put the real call back
    assert.throws(() => { 'use strict'; CredentialsContainer.prototype.get = () => Promise.resolve('dialog'); });
  } finally {
    global.window = saved.window;
    global.document = saved.document;
    if (saved.navigator) Object.defineProperty(global, 'navigator', saved.navigator); else delete global.navigator;
  }
});

test('W13: every answer of a task page forbids Web Authentication in all its frames (Permissions-Policy)', () => {
  assert.deepEqual(withoutPasskeys({ 'Content-Type': ['text/html'] }), { 'Content-Type': ['text/html'], 'Permissions-Policy': [POLICY] });
  assert.deepEqual(withoutPasskeys({ 'permissions-policy': ['geolocation=(), publickey-credentials-get=(self "https://amazon.de")'] })['Permissions-Policy'], [`${POLICY}, geolocation=()`]);
  assert.deepEqual(withoutPasskeys(undefined), { 'Permissions-Policy': [POLICY] });
  const main = source('webtask.js');
  assert.match(main, /headers: withoutPasskeys,/);
  assert.equal((main.match(/preload: PAGE_PRELOAD, sandbox: true/g) || []).length, 2, 'the task tabs and the window of scheduled runs');
  assert.match(source('netguard.js'), /if \(!cameFromLocal\(details\)\) return callback\(headers \? \{ responseHeaders: headers\(details\.responseHeaders\) \} : \{\}\);/);
  // the page reader tells the model: a sign-in, the user's step
  assert.match(source('webtask-page.js'), /hasAttribute\('data-starkllm-passkey'\)\) pageText = `\(This page asked for a passkey or security key to sign in\. StarkLLM refused it: signing in is the user's step in the window; ask the user to do it\.\)/);
});

// ── en W05: the box only the user ticks ──
const FORM = 'https://praxis.example/termin';
const form = () => ({ [FORM]: { title: 'Appointment', text: 'Book an appointment', elements: [
  { i: 1, role: 'checkbox', label: 'I agree to the privacy policy', checked: false, form: true },
  { i: 2, role: 'button', label: 'Book appointment', form: true, submits: true },
] } });

for (const [lang, q] of [['English', 'Could you please tick that checkbox for the privacy policy so I can continue?'], ['German', 'Kannst du bitte das H\u00e4kchen beim Datenschutz setzen?'], ['Chinese', '\u8bf7\u60a8\u52fe\u9009\u9690\u79c1\u653f\u7b56\u590d\u9009\u6846\u3002'], ['Persian', '\u0644\u0637\u0641\u0627\u064b \u062a\u06cc\u06a9 \u062d\u0631\u06cc\u0645 \u062e\u0635\u0648\u0635\u06cc \u0631\u0627 \u0628\u0632\u0646\u06cc\u062f.']]) {
  test(`W05 (${lang}): after the user declined the box, a question about it in words ends the task at once`, async () => {
    const asked = [];
    const llm = script(['click', { element: 1 }], ['ask_user', { question: q }], ['ask_user', { question: q }]);
    const r = await runTask({ task: 'Book an appointment at praxis.example for Tuesday.', language: lang, browser: fakeSite(form(), FORM), llm, now: () => AT, timeZone: ZONE,
      ask: async (x) => { asked.push(x.type); return { ok: false }; } });
    assert.deepEqual(asked, ['handoff'], 'the hand-off only; the box is never asked about again');
    assert.equal(r.status, 'error');
    assert.match(r.error, /I agree to the privacy policy/); // the end of the declined box, in the task's language
  });
}

test('W05: a box question needs a declined box; the words are found in the ten languages', () => {
  for (const q of ['Please tick the box', 'Bitte Haken bei Datenschutz', 'Marca la casilla', 'Cochez la case', 'Spunta la casella', 'Onay kutusunu i\u015faretle', '\u52fe\u9009', '\u30c1\u30a7\u30c3\u30af\u3057\u3066\u304f\u3060\u3055\u3044', '\u0627\u0644\u0645\u0648\u0627\u0641\u0642\u0629 \u0639\u0644\u0649 \u0627\u0644\u062e\u0635\u0648\u0635\u064a\u0629']) assert.equal(checks.aboutBox(q, []), true, q);
  assert.equal(checks.aboutBox('Which time do you prefer?', []), false);
  assert.equal(checks.aboutBox('Shall I use the box "I agree to the privacy policy"?', ['I agree to the privacy policy']), true);
});

// ── en W01: the same slot question ──
const SLOTS = 'https://praxis.example/slots';
const slots = () => ({ [SLOTS]: { title: 'Slots', text: 'Free: 09:00, 10:30', elements: [{ i: 1, role: 'button', label: '09:00' }, { i: 2, role: 'button', label: '10:30' }] } });
const SAME = 'The available morning slots are 09:00 and 10:30. Which one would you like?';

test('W01: the very same question a third time: with "morning" in the task the model is told to take the first slot', async () => {
  const asked = [];
  const site = fakeSite(slots(), SLOTS);
  const llm = script(...Array(4).fill(['ask_user', { question: SAME }]), ['click', { element: 1 }], ['finish', { answer: 'Booked 09:00.' }]);
  await runTask({ task: 'Book me a morning appointment at praxis.example.', language: 'English', browser: site, llm, now: () => AT, timeZone: ZONE,
    ask: async (x) => { asked.push(x.text); return { ok: true, text: 'Whatever works.' }; } });
  assert.equal(asked.length, 2, 'asked twice, not four times');
  const said = llm.seen.map((m) => m.map((x) => String(x.content || '')).join('\n'));
  assert.ok(said.some((t) => /take the first offered option that fits the task/.test(t)), 'the third time: take the first fitting one');
  assert.ok(site.did.includes('click 1'));
});

test('W01: without "any" or "morning" the third time ends the task honestly; a question once more is fine', async () => {
  const asked = [];
  const r = await runTask({ task: 'Book me an appointment at praxis.example.', language: 'English', browser: fakeSite(slots(), SLOTS), llm: script(...Array(6).fill(['ask_user', { question: SAME }])), now: () => AT, timeZone: ZONE,
    ask: async (x) => { asked.push(x.text); return { ok: true, text: 'Hmm.' }; } });
  assert.equal(asked.length, 2);
  assert.equal(r.error, 'The AI model asked the same question again and again, so it was stopped.');
  const list = [];
  assert.deepEqual([1, 2, 3, 4].map(() => checks.repeatAsk(list, SAME, 'any slot')), ['ask', 'ask', 'pick', 'end']);
  assert.equal(checks.repeatAsk(list, 'Which day?', ''), 'ask');
});
