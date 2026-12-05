// Web tasks, 2.7.2: data about the user that the user did not give is not typed (webtask-core.js, webtask-page.js).
// Found in a Persian "monthly" sign-up task: the model typed the invented "alex.muster@example.com" into the e-mail
// field without asking. Now the user fills such a field in the window, unless the value is the user's own words.
// Arabic and Persian words are \u escapes (docs/RULES.md, R2).
const test = require('node:test');
const assert = require('node:assert/strict');
const { runTask, isPersonalField, isSecretField, systemPrompt } = require('../webtask-core');
const { createFlow } = require('../webtask-rules');
const { PAGE_SCRIPT } = require('../webtask-page');

const FA_EMAIL = '\u0646\u0634\u0627\u0646\u06cc \u0627\u06cc\u0645\u06cc\u0644'; // the label of the field in the test
const INVENTED = 'alex.muster@example.com';

function fakeBrowser(page) {
  const typed = [];
  return {
    typed,
    hasPage: () => true,
    address: () => page.url,
    async open() {},
    async snapshot() { return { url: page.url, title: 'Sign up', text: page.text || 'Monthly plan', more: false, elements: page.elements.map((e) => ({ ...e })) }; },
    async click() { return { done: true }; },
    async focusInfo(i) { const el = page.elements.find((e) => e.i === i); return { kind: el.kind || '', personal: el.personal === true, label: el.label, ...(el.search ? { search: true } : {}) }; },
    async type(i, text, enter) { typed.push([i, text, Boolean(enter)]); return {}; },
    async select() { return {}; },
    async scroll() {},
    async back() {},
    async read() { return page.text || ''; },
  };
}

function script(...calls) {
  const seen = [];
  const llm = async (messages) => {
    seen.push(messages[1].content);
    const c = calls.shift();
    if (!c) return { content: 'no more steps' };
    return { tool_calls: [{ function: { name: c[0], arguments: c[1] || {} } }] };
  };
  llm.seen = seen;
  return llm;
}

const signUp = () => ({ url: 'https://plans.example/signup', elements: [
  { i: 1, role: 'textbox', label: FA_EMAIL },
  { i: 2, role: 'textbox', label: 'Field 2', personal: true },
  { i: 3, role: 'searchbox', label: 'Search the help', search: true },
  { i: 4, role: 'textbox', label: 'Coupon' },
  { i: 5, role: 'textbox', label: 'Name' },
] });

async function run(task, llm, { answer = { ok: true }, page = signUp(), ...more } = {}) {
  const asked = [];
  const events = [];
  const browser = fakeBrowser(page);
  const ask = async (q) => { asked.push(q); return typeof answer === 'function' ? answer(q) : answer; };
  const result = await runTask({ task, browser, llm, ask, emit: (e) => events.push(e), ...more });
  return { result, asked, events, browser };
}

test('an invented e-mail address is not typed: the user fills the field in the window', async () => {
  const llm = script(['type_text', { element: 1, text: INVENTED }], ['finish', { answer: 'Done.' }]);
  const { asked, browser, events, result } = await run('Sign me up for the monthly plan on plans.example', llm);
  assert.deepEqual(browser.typed, [], 'nothing was typed');
  assert.equal(asked.length, 1);
  assert.equal(asked[0].type, 'handoff');
  assert.equal(asked[0].text, FA_EMAIL);
  assert.match(llm.seen[1], /is for data about the user, and what you wanted to type there was not given by the user, so nothing was typed: the user filled the field in the window/);
  assert.ok(events.some((e) => e.type === 'step' && e.action === 'user'));
  assert.ok(!events.some((e) => e.type === 'step' && e.action === 'type'));
  assert.equal(result.status, 'done');
  // the user does not fill it: the model is told to end, and still nothing is typed
  const no = script(['type_text', { element: 1, text: INVENTED }], ['finish', { answer: 'The e-mail address is missing.' }]);
  const refused = await run('Sign me up for the monthly plan on plans.example', no, { answer: { ok: false } });
  assert.deepEqual(refused.browser.typed, []);
  assert.match(no.seen[1], /The user did not fill the field either\. Do not make up such data: finish and say what is missing\./);
});

test('the signs of the page count without any word, and so does the shape of an e-mail address in a field that says nothing', async () => {
  const byPage = script(['type_text', { element: 2, text: 'Alex Muster' }], ['finish', { answer: 'Done.' }]);
  const one = await run('Sign me up for the monthly plan', byPage);
  assert.deepEqual(one.browser.typed, []);
  assert.equal(one.asked[0].type, 'handoff');
  const byShape = script(['type_text', { element: 4, text: INVENTED }], ['type_text', { element: 5, text: 'Alex Muster' }], ['finish', { answer: 'Done.' }]);
  const two = await run('Sign me up for the monthly plan', byShape);
  assert.deepEqual(two.browser.typed, []);
  assert.deepEqual(two.asked.map((q) => [q.type, q.text]), [['handoff', 'Coupon'], ['handoff', 'Name']]);
});

test('what the user gave is typed: in the task, in the task before, or as an answer in the chat', async () => {
  const task = 'Sign me up for the monthly plan with anna.berg@posteo.example, my name is Anna Berg';
  const llm = script(['type_text', { element: 1, text: 'anna.berg@posteo.example' }], ['type_text', { element: 1, text: 'Anna.Berg@Posteo.example ' }], ['type_text', { element: 2, text: 'Berg' }], ['type_text', { element: 5, text: 'Anna Berg' }],
    ['type_text', { element: 1, text: 'anna.berg@gmail.example' }], ['finish', { answer: 'Done.' }]);
  const { asked, browser } = await run(task, llm);
  assert.deepEqual(browser.typed.map((x) => x[1]), ['anna.berg@posteo.example', 'Anna.Berg@Posteo.example ', 'Berg', 'Anna Berg']);
  assert.deepEqual(asked.map((q) => q.type), ['handoff'], 'another address than the one given is the user\'s to type');
  // the task before
  const follow = script(['type_text', { element: 1, text: 'anna.berg@posteo.example' }], ['finish', { answer: 'Done.' }]);
  const second = await run('Now the yearly plan too', follow, { previous: { task, answer: 'Signed up.' } });
  assert.equal(second.browser.typed.length, 1);
  assert.equal(second.asked.length, 0);
  // the model asks, the user answers in the chat, the answer is typed
  const asks = script(['ask_user', { question: 'Which e-mail address should I use?' }], ['type_text', { element: 1, text: 'cem@posta.example' }], ['finish', { answer: 'Done.' }]);
  const third = await run('Sign me up for the monthly plan', asks, { answer: (q) => (q.type === 'question' ? { ok: true, text: 'cem@posta.example please' } : { ok: true }) });
  assert.deepEqual(third.asked.map((q) => q.type), ['question']);
  assert.deepEqual(third.browser.typed, [[1, 'cem@posta.example', false]]);
});

test('a search box and a field that is not about a person are typed into as before', async () => {
  const llm = script(['type_text', { element: 3, text: 'cancel a plan', press_enter: true }], ['type_text', { element: 3, text: INVENTED }], ['type_text', { element: 4, text: 'SPRING' }], ['finish', { answer: 'Done.' }]);
  const { asked, browser } = await run('Find out on plans.example how to cancel a plan', llm);
  assert.deepEqual(browser.typed, [[3, 'cancel a plan', true], [3, INVENTED, false], [4, 'SPRING', false]]);
  assert.deepEqual(asked, []);
  // clearing a field is no data
  const clear = script(['type_text', { element: 1, text: '' }], ['finish', { answer: 'Done.' }]);
  const cleared = await run('Sign me up', clear);
  assert.deepEqual(cleared.browser.typed, [[1, '', false]]);
});

test('a scheduled run, where nobody is there, types nothing into such a field', async () => {
  const llm = script(['type_text', { element: 1, text: INVENTED }], ['finish', { answer: 'Nothing done.' }]);
  const { asked, browser } = await run('Look at plans.example', llm, { lookOnly: true });
  assert.deepEqual(browser.typed, []);
  assert.deepEqual(asked, []);
});

test('the labels of such fields in the ten languages; other fields are none', () => {
  const yes = ['E-mail', 'Email address', 'E-Mail-Adresse', 'Correo electrónico', 'Adresse e-mail', 'Indirizzo email', 'E-posta adresi', FA_EMAIL, '\u0627\u06cc\u0645\u06cc\u0644', '\u0627\u0644\u0628\u0631\u064a\u062f \u0627\u0644\u0625\u0644\u0643\u062a\u0631\u0648\u0646\u064a', '邮箱', 'メールアドレス',
    'First name', 'Last name', 'Vorname', 'Nachname', 'Prénom', 'Apellidos', 'Cognome', 'Soyadı', 'Name', 'Name *', 'Your name', 'Nombre', '\u0646\u0627\u0645', '\u0646\u0627\u0645 \u062e\u0627\u0646\u0648\u0627\u062f\u06af\u06cc', '\u0627\u0644\u0627\u0633\u0645', '姓名', '氏名',
    'Phone', 'Telefonnummer', 'Téléphone', 'Mobile number', 'Cep telefonu', '\u0634\u0645\u0627\u0631\u0647 \u062a\u0644\u0641\u0646', '\u0631\u0642\u0645 \u0627\u0644\u0647\u0627\u062a\u0641', '手机号', '電話番号',
    'Street and number', 'Straße', 'Address line 1', 'Adresse', 'Dirección', 'Postleitzahl', 'ZIP', 'Postal code', '\u06a9\u062f \u067e\u0633\u062a\u06cc', '\u0622\u062f\u0631\u0633', '住所',
    'Date of birth', 'Geburtsdatum', 'Date de naissance', 'Fecha de nacimiento', 'Doğum tarihi', '\u062a\u0627\u0631\u06cc\u062e \u062a\u0648\u0644\u062f', '\u062a\u0627\u0631\u064a\u062e \u0627\u0644\u0645\u064a\u0644\u0627\u062f', '生年月日'];
  for (const label of yes) assert.equal(isPersonalField({ label }), true, label);
  const no = ['Search', 'Coupon', 'Message', 'Quantity', 'Name of the list', 'File name', 'Project name', 'User name', 'Subject', 'Comment', 'From', 'To', 'City or station', 'Zipper colour', '\u062b\u0628\u062a \u0646\u0627\u0645', '\u062c\u0633\u062a\u062c\u0648', '\u0639\u0646\u0648\u0627\u0646'];
  for (const label of no) assert.equal(isPersonalField({ label }), false, label);
  assert.equal(isPersonalField({ label: 'x', personal: true }), true);
  assert.equal(isPersonalField(null), false);
  // a secret stays a secret (asked first); the rule is in the prompt of the model too
  assert.equal(isSecretField({ label: 'IBAN' }), true);
  assert.match(systemPrompt('English'), /Never make up data about the user \(a name, an e-mail address, a phone number, an address, a date of birth\)/);
});

test('fromUser: letters and digits of the task, the task before and the answers, in any case', () => {
  const flow = createFlow({ task: 'Use anna.berg@posteo.example and +49 170 1234567', previous: { task: 'I am Anna Berg' } });
  for (const x of ['anna.berg@posteo.example', 'ANNA.BERG@posteo.example', '+49 (170) 123-4567', 'Anna', 'Berg', '']) assert.equal(flow.fromUser(x), true, x);
  for (const x of [INVENTED, 'Alex', '+49 170 7654321', 'berg@posteo.example.evil.example']) assert.equal(flow.fromUser(x), false, x);
  flow.answer('It is Cem Kaya, born 3.5.1990', 'https://plans.example/');
  assert.equal(flow.fromUser('Cem Kaya'), true);
  assert.equal(flow.fromUser('3.5.1990'), true);
});

// ------------------------------------------------------------------ the page: a small document
const all = [];
class El {
  constructor(tag, attrs = {}, ...kids) {
    this.tagName = tag.toUpperCase(); this.attrs = attrs; this.kids = kids.filter((k) => k instanceof El); this.parentElement = null;
    this.words = kids.filter((k) => typeof k === 'string').join(' ');
    for (const k of this.kids) k.parentElement = this;
    this.disabled = false; this.isContentEditable = false; this.value = attrs.value || ''; this.checked = false;
  }
  get innerText() { return [this.words, ...this.kids.map((k) => k.innerText)].join(' ').trim(); }
  get id() { return this.attrs.id || ''; }
  get type() { return this.attrs.type || (this.tagName === 'BUTTON' ? 'submit' : 'text'); }
  get maxLength() { return this.attrs.maxlength ? Number(this.attrs.maxlength) : -1; }
  get href() { return this.attrs.href || ''; }
  get src() { return this.attrs.src || ''; }
  get form() { return ['INPUT', 'BUTTON', 'SELECT', 'TEXTAREA'].includes(this.tagName) ? this.closest('form') : undefined; }
  get elements() { return this.tree().filter((x) => ['INPUT', 'BUTTON', 'SELECT', 'TEXTAREA'].includes(x.tagName)); }
  getAttribute(n) { return n in this.attrs ? String(this.attrs[n]) : null; }
  hasAttribute(n) { return n in this.attrs; }
  setAttribute(n, v) { this.attrs[n] = v; }
  removeAttribute(n) { delete this.attrs[n]; }
  tree() { return this.kids.flatMap((k) => [k, ...k.tree()]); }
  contains(x) { return x === this || this.tree().includes(x); }
  matches(sel) {
    return sel.split(',').some((one) => {
      const m = one.trim().match(/^([a-z]*)((?:\[[^\]]+\])*)(?::not\(\[type=hidden\]\))?$/i);
      if (!m) return false;
      if (m[1] && m[1].toUpperCase() !== this.tagName) return false;
      if (/:not/.test(one) && this.attrs.type === 'hidden') return false;
      return (m[2].match(/\[[^\]]+\]/g) || []).every((a) => { const [n, v] = a.slice(1, -1).split('='); return n in this.attrs && (v === undefined || String(this.attrs[n]) === v.replace(/"/g, '')); });
    });
  }
  closest(sel) { for (let p = this; p; p = p.parentElement) if (p.matches(sel)) return p; return null; }
  querySelectorAll(sel) { return this.tree().filter((x) => x.matches(sel)); }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
  getBoundingClientRect() { return { left: 0, top: 10, width: 100, height: 20, bottom: 30 }; }
  compareDocumentPosition(x) { return all.indexOf(x) > all.indexOf(this) ? 4 : 2; }
}
const h = (tag, attrs, ...kids) => new El(tag, attrs, ...kids);
function look(html) {
  all.length = 0;
  all.push(html, ...html.tree());
  const window = { innerHeight: 800, innerWidth: 1000, scrollY: 0, getComputedStyle: () => ({ visibility: 'visible', display: 'block', opacity: '1', position: 'static' }) };
  const document = { documentElement: Object.assign(html, { scrollHeight: 500 }), body: html.kids[0], title: 'x', querySelector: (s) => html.querySelector(s), querySelectorAll: (s) => html.querySelectorAll(s), getElementById: () => null };
  // eslint-disable-next-line no-new-func
  new Function('window', 'document', 'location', 'CSS', 'Node', 'URL', PAGE_SCRIPT)(window, document, { href: 'https://plans.example/signup', hostname: 'plans.example' }, { escape: (x) => x }, { DOCUMENT_POSITION_FOLLOWING: 4 }, URL);
  const out = {};
  for (const e of window.__starkllm.snapshot().elements) out[e.label] = e;
  return out;
}
const field = (name, attrs = {}) => h('input', { 'aria-label': name, ...attrs });

test('the page: a field for data about a person is known by its type, its autocomplete hint or its technical name', () => {
  const els = look(h('html', {}, h('body', {}, h('form', { method: 'post' },
    field('a', { type: 'email' }), field('b', { type: 'tel' }), field('c', { autocomplete: 'given-name' }), field('d', { autocomplete: 'shipping street-address' }), field('e', { autocomplete: 'bday-year' }),
    field('f', { name: 'user_email' }), field('g', { name: 'firstName' }), field('h', { id: 'billing.lastname'.replace('lastname', 'last_name') }), field('i', { name: 'plz' }), field('j', { name: 'dob' }), field('k', { name: 'phoneNumber' }),
    field('n', { name: 'q' }), field('o', { name: 'coupon' }), field('p', { name: 'username_search', type: 'search' }), field('r', { name: 'filename' }), field('s', { name: 'quantity', type: 'number' }), field('t', { name: 'emailing_list_title' }),
    field('u', { name: 'cardnumber', autocomplete: 'cc-number' }), field('v', { type: 'password', name: 'email_password' })))));
  assert.deepEqual(Object.values(els).filter((e) => e.personal).map((e) => e.label), ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k']);
  assert.equal(els.u.kind, 'payment');
  assert.equal(els.v.kind, 'password');
});
