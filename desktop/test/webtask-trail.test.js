// Web tasks that got nowhere (MSI 18 Dec 2026, a local model): W17 (flights, en/zh) met the same error page until all 30
// steps were used, searched a round trip although one way was asked, and wrote that the flights were "not open yet"; W09
// (prices in 3 shops, de) stopped after one price from one shop. Stand-in pages and scripted models, our own wording.
// Arabic and Persian words are \u escapes (docs/RULES.md, R2).
const test = require('node:test');
const assert = require('node:assert');
const { runTask } = require('../webtask-core');
const { createTrail, failsAs, roundTripSet, shopsOf, siteKey } = require('../webtask-trail');
const { createClaims } = require('../webtask-claims');
const { endText, unseenClaimText, LANGUAGE_CODES } = require('../webtask-texts');

const link = (i, label, href) => ({ i, role: 'link', label, href, nav: true });
const page = (title, text, elements = []) => ({ title, text, elements });

// pages: address -> page, or a function (the click on element i goes to clicks[address][i])
function site(pages, clicks = {}) {
  let at = '';
  const log = [];
  const get = () => pages[at] || page('Not found', '404 not found');
  return {
    log,
    hasPage: () => Boolean(at),
    address: () => at,
    async open(url) { at = url; log.push(`open ${url}`); },
    async snapshot() { const p = get(); return { url: at, scroll: 0, more: false, ...p, elements: p.elements.map((e) => ({ ...e })) }; },
    async click(i) { log.push(`click ${i}`); const go = (clicks[at] || {})[i]; if (typeof go === 'function') go(pages); else if (go) at = go; return {}; },
    async focusInfo() { return {}; }, async type() { return {}; }, async select(i, o) { return o; }, async scroll() {}, async back() { log.push('back'); },
    async read() { return get().text; },
  };
}
const call = (name, args = {}) => ({ tool_calls: [{ function: { name, arguments: args } }] });
// the model: a list of steps; the last one again and again
function model(steps) {
  const seen = [];
  let k = 0;
  const llm = async (messages, tools, how) => {
    seen.push({ user: messages[1].content, tools: (tools || []).map((t) => t.function.name), how });
    const next = steps[Math.min(k++, steps.length - 1)];
    return typeof next === 'function' ? next(messages[1].content) : next;
  };
  llm.seen = seen;
  return llm;
}
async function run(task, browser, steps, more = {}) {
  const llm = model(steps);
  const asked = [];
  const r = await runTask({ task, browser, llm, ask: async (q) => { asked.push(q); return { ok: true, text: 'ok' }; }, siteRule: () => 'allow', cookies: 'necessary', ...more });
  return { r, llm, asked, log: browser.log };
}

const OOPS = page('Flights', 'Oops, something went wrong. Please try again.', [{ i: 1, role: 'button', label: 'Reload' }]);
const A = 'https://flights-a.example/';
const B = 'https://flights-b.example/';
const TABLE = page('Flights B', 'Berlin to New York, 10 February: LH 400, 09:10, 412 EUR', [link(1, 'Details', `${B}d`)]);
const FLIGHT = 'Find a one-way flight from Berlin to New York on 10 February and make a table.';

// ── 1. the same error page ──
test('W17: after the same error page twice the site is left, and another one gives the answer', async () => {
  const { r, llm, log } = await run(FLIGHT, site({ [A]: OOPS, [B]: TABLE }), [
    call('open_url', { url: A }), call('click', { element: 1 }), call('click', { element: 1 }), call('open_url', { url: A }),
    call('open_url', { url: B }), call('finish', { answer: 'LH 400, 09:10, 412 EUR (flights-b.example). flights-a.example only showed an error page.' })]);
  assert.strictEqual(r.status, 'done');
  assert.deepStrictEqual(log, [`open ${A}`, 'click 1', `open ${B}`], 'no second reload, not opened again');
  assert.match(llm.seen[2].user, /flights-a\.example showed an error page again.*Use another site.*search_web/);
});

test('W17: when the second site fails too, only "finish" is left and the model says what it found and what not', async () => {
  const { r, llm } = await run(FLIGHT, site({ [A]: OOPS, [B]: { ...OOPS, title: 'B' } }), [
    call('open_url', { url: A }), call('click', { element: 1 }), call('open_url', { url: B }), call('click', { element: 1 }),
    call('finish', { answer: 'I could not get a result: both sites only showed an error page.' })]);
  assert.strictEqual(r.status, 'done');
  assert.deepStrictEqual(llm.seen[4].tools, ['finish']);
  assert.match(llm.seen[4].user, /Call finish now.*flights-a\.example, flights-b\.example.*what you did not find/);
});

test('W17: a model that does not finish is ended early, in the language of the task, with its notes', async () => {
  const { r, llm } = await run(FLIGHT, site({ [A]: OOPS, [B]: { ...OOPS, title: 'B' } }), [
    call('open_url', { url: A }), call('note', { text: 'Flights A has no working search' }), call('click', { element: 1 }), call('open_url', { url: B }), call('click', { element: 1 })], { language: 'German' });
  assert.strictEqual(r.status, 'error');
  assert.ok(llm.seen.length <= 8, `${llm.seen.length} calls, not 30`);
  assert.match(r.error, /^Die Aufgabe wurde vorzeitig beendet, weil flights-a\.example, flights-b\.example .*Bis dahin notiert: flights-a\.example: Flights A has no working search/);
});

test('a small model that answers in JSON gets only "finish" at the end as well', async () => {
  const json = (action, ref, text) => ({ content: JSON.stringify({ action, ref, text, reason: '' }) });
  const { llm } = await run(FLIGHT, site({ [A]: OOPS, [B]: { ...OOPS, title: 'B' } }), [
    json('search', 0, A), json('click', 1, ''), json('search', 0, B), json('click', 1, ''), json('finish', 0, 'No result: both sites showed an error.')],
  { model: { small: true, json: true, plan: false } });
  const last = llm.seen[llm.seen.length - 1];
  assert.deepStrictEqual(last.how.format.properties.action.enum, ['finish']);
});

test('steps that only bring back pages already seen end the same way, going through a list does not', () => {
  const shot = (k) => ({ url: `${A}${k}`, title: `p${k}`, text: `page ${k} with a text`, elements: [] });
  const walk = (urls) => {
    const t = createTrail({ task: 'Find the opening hours' });
    return urls.map((k) => t.look(shot(k), { action: 'click' }, '', 1)).filter(Boolean);
  };
  assert.match(walk([1, 2, 1, 2, 1, 2, 1, 2])[0], /only brought back pages you had already seen/);
  assert.deepStrictEqual(walk([0, 1, 0, 2, 0, 3, 0, 4, 0, 5, 0, 6, 0]), []);
});

test('error pages in ten languages; a page that works, an article and a form that names its error are none', () => {
  const one = (text, elements = [], url = A) => ({ url, title: '', text, elements });
  for (const text of ['Something went wrong', 'Access denied', '503 Service Unavailable', 'Hoppla! Ein Fehler ist aufgetreten.', 'Etwas ist schiefgelaufen', 'Zugriff verweigert', 'Se ha producido un error', 'Acceso denegado', 'Une erreur est survenue',
    'Acc\u00e8s refus\u00e9', 'Si \u00e8 verificato un errore', 'Accesso negato', 'Bir hata olu\u015ftu', 'Eri\u015fim engellendi', '出了点问题', '访问被拒绝', '加载失败', 'エラーが発生しました', 'アクセスが拒否されました', '\u062d\u062f\u062b \u062e\u0637\u0623', '\u062a\u0645 \u0631\u0641\u0636 \u0627\u0644\u0648\u0635\u0648\u0644', '\u062e\u0637\u0627\u06cc\u06cc \u0631\u062e \u062f\u0627\u062f', '\u062f\u0633\u062a\u0631\u0633\u06cc \u0645\u0633\u062f\u0648\u062f \u0634\u062f']) {
    assert.strictEqual(failsAs(one(text), false), 'flights-a.example error', text);
  }
  assert.strictEqual(failsAs(one('', []), false), 'flights-a.example empty');
  const field = { i: 1, role: 'textbox', label: 'Date' };
  assert.strictEqual(failsAs(one('An error occurred: please choose a date.', [field]), false), '', 'a form that says what is wrong');
  assert.strictEqual(failsAs(one('Oops, something went wrong', [field, { i: 2, role: 'button', label: 'Neu laden' }]), false), 'flights-a.example error', 'a search form around the error');
  assert.strictEqual(failsAs(one('Something went wrong', [field, { i: 2, role: 'button', label: 'Retry' }]), true), '', 'a form of a task that sends');
  assert.strictEqual(failsAs(one(`How to fix "something went wrong". ${'A long help article. '.repeat(90)}`), false), '');
  assert.strictEqual(failsAs(one('LH 400, 412 EUR', [link(1, 'Book', A)]), false), '');
});

test('a product that is out of stock is no error page: the shop is not left', () => {
  const page = (text) => ({ url: 'https://shop.example/p/1', title: 'Kettle', text, elements: [{ i: 1, role: 'link', label: 'Home' }] });
  for (const text of ['Kettle 1.7 l. Currently unavailable.', 'Kettle. This item is temporarily unavailable.', 'Wasserkocher, derzeit nicht verf\u00fcgbar']) assert.strictEqual(failsAs(page(text), false), '', text);
  for (const text of ['503 Service Unavailable', 'Service Temporarily Unavailable', 'This site is currently unavailable.']) assert.notStrictEqual(failsAs(page(text), false), '', text);
});

test('a link to another site and going back are ways out of a failing page; the user\'s turn clears the list', () => {
  const t = createTrail({ task: 'Find the opening hours' });
  const snap = { url: A, title: '', text: 'Access denied', elements: [{ i: 1, role: 'button', label: 'OK' }, link(2, 'Partner', B)] };
  t.look(snap, { action: 'open_url' }, '', 1);
  t.look(snap, { action: 'open_url' }, '', 2);
  assert.match(t.before({ name: 'click', args: { element: 1 } }, snap).note, /does not work for this task/);
  assert.strictEqual(t.before({ name: 'click', args: { element: 2 } }, snap), null);
  for (const name of ['go_back', 'search_web', 'ask_user', 'finish']) assert.strictEqual(t.before({ name, args: {} }, snap), null, name);
  t.reset();
  assert.strictEqual(t.before({ name: 'open_url', args: { url: A } }, snap), null);
});

test('no trail in a project folder or a local tool', () => {
  const t = createTrail({ on: false, task: FLIGHT });
  const snap = { url: A, ...OOPS };
  for (let k = 0; k < 9; k++) assert.strictEqual(t.look(snap, { action: 'click' }, 'x', k), 'x');
  assert.strictEqual(t.before({ name: 'click', args: { element: 1 } }, snap), null);
  assert.strictEqual(t.judge('The flights are sold out.', 1), null);
  assert.strictEqual(t.honest('The flights are sold out.', 'English'), 'The flights are sold out.');
});

test('two steps before the end the model is told to finish with what it has', async () => {
  const pages = {};
  for (let k = 0; k < 9; k++) pages[`${A}${k}`] = page(`p${k}`, `Text ${k}`);
  const { llm } = await run('Find the opening hours of the museum', site(pages), [...Array(9).keys()].map((k) => call('open_url', { url: `${A}${k}` })), { maxSteps: 6 });
  assert.ok(llm.seen.slice(0, 3).every((x) => !/steps are left/.test(x.user)));
  assert.match(llm.seen[3].user, /Only 3 steps are left/);
});

// ── 2. one way, and what a site did not say ──
const form = (kind, done = 'Search') => page('Flights', 'Where to?', [{ i: 1, role: 'combobox', label: kind }, { i: 2, role: 'textbox', label: 'Return' }, { i: 3, role: 'button', label: done }]);

test('W17 zh: the search waits while the form is a round trip and one way was asked', async () => {
  const R = `${A}results`;
  const { r, log, llm, asked } = await run('找一张2月10日从柏林到纽约的单程机票', site({ [A]: form('Round trip'), [R]: TABLE }, { [A]: { 1: (p) => { p[A] = form('One way'); }, 3: R } }), [
    call('open_url', { url: A }), call('click', { element: 3 }), call('click', { element: 1 }), call('click', { element: 3 }), call('finish', { answer: 'LH 400，09:10，412 欧元。' })], { language: 'Chinese' });
  assert.deepStrictEqual(log, [`open ${A}`, 'click 1', 'click 3']);
  assert.match(llm.seen[1].user, /asks for one way, but the form on this page is set to a round trip/);
  assert.strictEqual(r.status, 'done');
  assert.deepStrictEqual(asked, []);
});

test('the round trip is seen as the form shows it, in ten languages; a task for a round trip is left alone', () => {
  for (const label of ['Round trip', 'Hin- und R\u00fcckflug', 'Ida y vuelta', 'Aller-retour', 'Andata e ritorno', 'Gidi\u015f d\u00f6n\u00fc\u015f', '往返', '往復', '\u0630\u0647\u0627\u0628 \u0648\u0639\u0648\u062f\u0629', '\u0631\u0641\u062a \u0648 \u0628\u0631\u06af\u0634\u062a']) {
    assert.strictEqual(roundTripSet(form(label)), true, label);
  }
  for (const label of ['One way', 'Nur Hinflug', '单程', '片道']) assert.strictEqual(roundTripSet(form(label)), false, label);
  const radio = (on) => ({ elements: [{ role: 'radio', label: 'Round trip', checked: on }, { role: 'radio', label: 'One way', checked: !on }] });
  assert.strictEqual(roundTripSet(radio(true)), true);
  assert.strictEqual(roundTripSet(radio(false)), false);
  assert.strictEqual(roundTripSet({ elements: [{ role: 'button', label: 'Round trip' }, { role: 'button', label: 'One way' }] }), false, 'two buttons: not known which is set');
  assert.strictEqual(roundTripSet({ elements: [{ role: 'select', label: 'Round trip or one way', value: 'Round trip' }] }), true);
  for (const task of ['Find a round trip from Berlin to Rome', 'Flug von Berlin nach Rom am 10.2., zur\u00fcck am 12.2.']) {
    const t = createTrail({ task });
    assert.strictEqual(t.look({ url: A, ...form('Round trip') }, null, '', 1), '');
    assert.strictEqual(t.before({ name: 'click', args: { element: 3 } }, { url: A, ...form('Round trip') }), null);
  }
});

const CLAIMS = {
  English: ['Flights for that date are not open for booking yet.', 'All tickets are sold out.', 'There are no flights on that day.'],
  German: ['Die Fl\u00fcge f\u00fcr dieses Datum sind noch nicht buchbar.', 'Alle Tickets sind ausverkauft.', 'An diesem Tag gibt es keine Fl\u00fcge.'],
  Spanish: ['Los vuelos para esa fecha todav\u00eda no est\u00e1n disponibles.', 'Los billetes est\u00e1n agotados.', 'No hay vuelos ese d\u00eda.'],
  French: ['Les vols pour cette date ne sont pas encore ouverts.', 'Les billets sont \u00e9puis\u00e9s.', "Il n'y a pas de vols ce jour-l\u00e0."],
  Italian: ['I voli per quella data non sono ancora disponibili.', 'I biglietti sono esauriti.', 'Non ci sono voli quel giorno.'],
  Turkish: ['Bu tarihin u\u00e7u\u015flar\u0131 hen\u00fcz a\u00e7\u0131lmad\u0131.', 'Biletler t\u00fckendi.', 'O g\u00fcn u\u00e7u\u015f yok.'],
  Chinese: ['该日期的航班尚未开放预订。', '机票已售罄。', '当天没有航班。'],
  Japanese: ['この日の便はまだ予約が開始されていません。', '航空券は売り切れです。', 'その日の便はありません。'],
  Arabic: ['\u0631\u062d\u0644\u0627\u062a \u0647\u0630\u0627 \u0627\u0644\u062a\u0627\u0631\u064a\u062e \u063a\u064a\u0631 \u0645\u062a\u0627\u062d\u0629 \u0628\u0639\u062f.', '\u0646\u0641\u062f\u062a \u0627\u0644\u062a\u0630\u0627\u0643\u0631.', '\u0644\u0627 \u062a\u0648\u062c\u062f \u0631\u062d\u0644\u0627\u062a \u0641\u064a \u0647\u0630\u0627 \u0627\u0644\u064a\u0648\u0645.'],
  Persian: ['\u067e\u0631\u0648\u0627\u0632\u0647\u0627\u06cc \u0627\u06cc\u0646 \u062a\u0627\u0631\u06cc\u062e \u0647\u0646\u0648\u0632 \u0628\u0627\u0632 \u0646\u0634\u062f\u0647 \u0627\u0633\u062a.', '\u0628\u0644\u06cc\u062a\u200c\u0647\u0627 \u062a\u0645\u0627\u0645 \u0634\u062f\u0647 \u0627\u0633\u062a.', '\u067e\u0631\u0648\u0627\u0632\u06cc \u062f\u0631 \u0627\u06cc\u0646 \u0631\u0648\u0632 \u0648\u062c\u0648\u062f \u0646\u062f\u0627\u0631\u062f.'],
};
for (const language of Object.keys(CLAIMS)) {
  test(`${language}: "not open yet", "sold out" and "no flights" need a page that says so`, () => {
    for (const claim of CLAIMS[language]) {
      const c = createClaims();
      c.read('Berlin to New York, choose a date');
      assert.match(c.judge(claim), /No page of this task said that/, claim);
      assert.strictEqual(c.judge(claim), '', 'one more try, once');
      assert.strictEqual(c.honest(`412 EUR.\n${claim}`, language), `${unseenClaimText(language)}\n\n412 EUR.`, claim);
    }
    // the same words on a page, also in another language
    const same = createClaims();
    for (const x of CLAIMS[language]) same.read(x);
    const german = createClaims();
    german.read('Noch nicht buchbar. Ausverkauft.');
    for (const c of [same, german]) for (const x of CLAIMS[language]) assert.strictEqual(c.honest(x, language), x, x);
  });
}

test('what is about the search itself, a "not sold out" and opening hours are no such claim', () => {
  const c = createClaims();
  for (const x of ['I found no flights for that date.', 'Ich habe keine Fl\u00fcge gefunden.', '没有找到航班。', 'The tickets are not sold out.', 'Die Tickets sind nicht ausverkauft.', 'There are no direct flights, only with one stop.', 'There are no flights under 400 EUR.',
    'The pharmacy is not open yet, it opens at 10:00.', 'Die Apotheke ist noch nicht ge\u00f6ffnet.', 'The search page showed an error.']) {
    assert.strictEqual(c.judge(x), '', x);
    assert.strictEqual(c.honest(x, 'English'), x, x);
  }
  const taken = createClaims();
  taken.read('Di 22.12. 09:00 belegt, 10:00 belegt');
  assert.strictEqual(taken.honest('Der 22.12. ist ausgebucht.', 'German'), 'Der 22.12. ist ausgebucht.', 'every slot of the day is taken');
  const footer = createClaims();
  footer.read('\u00a9 2026 All rights reserved. Todos los derechos reservados. Tous droits r\u00e9serv\u00e9s.');
  assert.notStrictEqual(footer.honest('The flights are sold out.', 'English'), 'The flights are sold out.', 'a footer is no evidence');
  const row = '| Shop | Price |\n| A | 12 EUR |\n| B | sold out |\n';
  assert.ok(c.honest(row, 'English').endsWith('| B | sold out |'), 'a row of a table stays');
});

test('W17 zh: an answer that blames the site goes back once; what stays is taken out with a line of the app', async () => {
  const claim = '该日期的航班尚未开放预订。';
  const { r, llm } = await run('找一张2月10日从柏林到纽约的单程机票', site({ [A]: form('One way') }), [call('open_url', { url: A }), call('finish', { answer: `没有得到结果。${claim}` })], { language: 'Chinese' });
  assert.match(llm.seen[2].user, /No page of this task said that/);
  assert.strictEqual(r.answer, `${unseenClaimText('Chinese')}\n\n没有得到结果。`);
});

// ── 3. prices in several shops ──
const PRICE = { 'amazon.de': '279,00', 'otto.de': '289,00', 'saturn.de': '285,00' };
const shops = () => site(Object.fromEntries(Object.entries(PRICE).map(([h, p]) => [`https://www.${h}/`, page(h, `Sony WH-1000XM5: ${p} \u20ac`)])));
const W09 = 'Vergleiche den Preis der Sony WH-1000XM5 in drei deutschen Online-Shops.';

test('W09 de: a finish after one of three shops goes on; each shop stands in the answer', async () => {
  const steps = [call('open_url', { url: 'https://www.amazon.de/' }), call('finish', { answer: 'Amazon: 279,00 \u20ac' }), call('open_url', { url: 'https://www.otto.de/' }), call('finish', { answer: 'Amazon: 279,00 \u20ac\nOtto: 289,00 \u20ac' }),
    call('open_url', { url: 'https://www.saturn.de/' }), call('finish', { answer: 'Amazon: 279,00 \u20ac\nOtto: 289,00 \u20ac' }), call('finish', { answer: 'Amazon: 279,00 \u20ac\nOtto: 289,00 \u20ac\nSaturn: 285,00 \u20ac' })];
  const { r, llm } = await run(W09, shops(), steps, { language: 'German' });
  assert.match(llm.seen[2].user, /asks for 3 shops, and you opened 1 \(www\.amazon\.de\)/);
  assert.match(llm.seen[4].user, /you opened 2/);
  assert.match(llm.seen[6].user, /does not say what came out at: www\.saturn\.de/);
  assert.strictEqual(r.status, 'done');
  assert.match(r.answer, /Saturn: 285,00/);
});

test('W09: a shop with an error page is left, the next ones are still read', async () => {
  const b = site({ 'https://www.amazon.de/': page('amazon.de', 'Zugriff verweigert', [{ i: 1, role: 'button', label: 'Neu laden' }]), 'https://www.otto.de/': page('otto', 'Sony: 289,00 \u20ac'), 'https://www.saturn.de/': page('saturn', 'Sony: 285,00 \u20ac') });
  const answer = 'Otto: 289,00 \u20ac\nSaturn: 285,00 \u20ac\nAmazon: kein Preis, die Seite zeigte nur einen Fehler.';
  const { r, llm } = await run(W09, b, [call('open_url', { url: 'https://www.amazon.de/' }), call('click', { element: 1 }), call('open_url', { url: 'https://www.otto.de/' }), call('open_url', { url: 'https://www.saturn.de/' }), call('finish', { answer })], { language: 'German' });
  assert.match(llm.seen[2].user, /Go on with the next shop/);
  assert.strictEqual(r.answer, answer);
});

test('W09: without new shops it is asked once only, never near the last step; a comparison site with three prices is enough', async () => {
  const same = await run(W09, shops(), [call('open_url', { url: 'https://www.amazon.de/' }), call('finish', { answer: 'Amazon: 279,00 \u20ac. Andere Shops konnte ich nicht finden.' })], { language: 'German' });
  assert.strictEqual(same.r.status, 'done');
  assert.strictEqual(same.llm.seen.length, 3);
  const t = createTrail({ task: W09, maxSteps: 30 });
  t.look({ url: 'https://www.amazon.de/', ...page('a', 'b') }, null, '', 1);
  assert.strictEqual(t.judge('Amazon: 279 \u20ac', 27), null);
  const c = createTrail({ task: W09 });
  c.look({ url: 'https://www.idealo.de/x', ...page('a', 'b') }, null, '', 1);
  assert.strictEqual(c.judge('| A | 279 \u20ac |\n| B | 285 \u20ac |\n| C | 289 \u20ac |', 5), null);
});

test('a follow-up keeps one way; the shops of the task before are not asked for again', () => {
  const t = createTrail({ task: 'And on the 14th?', before: `${FLIGHT} ${W09}` });
  assert.match(t.look({ url: A, ...form('Round trip') }, null, '', 1), /one way/);
  assert.strictEqual(t.judge('412 EUR', 3), null);
});

test('the shops of a task: counted or named, in ten languages; other numbers do not count', () => {
  for (const task of [W09, 'Compare the price in 3 different online stores', 'Compara el precio en tres tiendas', 'Compare le prix dans trois boutiques', 'Confronta il prezzo in tre negozi', '\u00dc\u00e7 ma\u011fazada fiyat\u0131n\u0131 kar\u015f\u0131la\u015ft\u0131r', '比较三家网店的价格', '3つのショップで価格を比較して',
    '\u0642\u0627\u0631\u0646 \u0627\u0644\u0633\u0639\u0631 \u0641\u064a \u062b\u0644\u0627\u062b\u0629 \u0645\u062a\u0627\u062c\u0631', '\u0642\u06cc\u0645\u062a \u0631\u0627 \u062f\u0631 \u0633\u0647 \u0641\u0631\u0648\u0634\u06af\u0627\u0647 \u0645\u0642\u0627\u06cc\u0633\u0647 \u06a9\u0646', 'Preis bei Amazon, MediaMarkt und Otto vergleichen']) {
    assert.strictEqual((shopsOf(task) || {}).count, 3, task);
  }
  assert.deepStrictEqual(shopsOf('Compare the price of the Moka pot 6 cups at shop-a.example and shop-b.example'), { count: 2, named: ['shop-a', 'shop-b'] });
  for (const task of ['What does it cost on amazon.de? Price, please', 'The price of 2 tickets for the museum', 'Find three opening times', FLIGHT]) assert.strictEqual(shopsOf(task), null, task);
  assert.deepStrictEqual(['www.amazon.de', 'shop.example.co.uk', 'localhost'].map(siteKey), ['amazon', 'example', 'localhost']);
});

// ── the rules of sending stay ──
test('a step that buys still asks the user, also right after a failing page', async () => {
  const asked2 = [];
  const P = `${B}item`;
  const { log } = await run('Book the ticket on flights-b.example', site({ [A]: OOPS, [P]: page('Ticket', 'Ticket 20 EUR', [{ i: 1, role: 'button', label: 'Book now', submits: true }]) }), [
    call('open_url', { url: A }), call('open_url', { url: A }), call('open_url', { url: P }), call('click', { element: 1 }), call('finish', { answer: 'Not bought.' })], { ask: async (q) => { asked2.push(q); return { ok: false }; } });
  assert.deepStrictEqual(asked2.map((q) => q.type), ['confirm']);
  assert.ok(!log.includes('click 1'));
});

test('the new texts of the app exist in all ten languages', () => {
  const english = 'The task was ended early, because a.example kept showing an error or the same page. No complete result was found. Noted until then: x';
  for (const language of Object.keys(LANGUAGE_CODES).filter((x) => x !== 'English')) {
    const end = endText(language, english);
    assert.ok(end.includes('a.example') && end.endsWith('x') && !/ended early|Noted/.test(end), `${language}: ${end}`);
    assert.notStrictEqual(unseenClaimText(language), unseenClaimText('English'), language);
  }
});
