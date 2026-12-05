// Web tasks, 2.7.2: three faults of the Windows test of the t4 build (qwen3.8:27b), each closed in code
// (webtask-basket.js, webtask-core.js):
//  W4 after a send the user allowed, the answer still said "Nothing was submitted or sent." (6 of 10 runs)
//  W2 an extra that was unticked was still listed as part of the basket (4 of 20 Persian answers)
//  W3 the question before a list choice that sends by itself did not show what would be sent
// Arabic and Persian words are \u escapes (docs/RULES.md, R2).
const test = require('node:test');
const assert = require('node:assert/strict');
const { runTask } = require('../webtask-core');
const { saysNothingSent, withoutNothingSent, saysIncluded, willSend, optionOf } = require('../webtask-basket');

function fakeBrowser(page) {
  const clicks = [];
  return {
    clicks,
    hasPage: () => true,
    address: () => page.url,
    async open() {},
    async snapshot() { return { url: page.url, title: page.title || 'Shop', text: page.text || '', more: false, elements: page.elements.map((e) => ({ ...e })) }; },
    async click(i) {
      clicks.push(i);
      const el = page.elements.find((e) => e.i === i);
      if (el && el.checked !== undefined) el.checked = !el.checked;
      if (el && el.leadsTo) Object.assign(page, el.leadsTo);
      return { done: true };
    },
    async focusInfo(i) { const el = page.elements.find((e) => e.i === i); return { kind: el.kind || '', label: el.label }; },
    async type(i, text) { page.elements.find((e) => e.i === i).value = String(text).slice(0, 60); return {}; },
    // a list whose page sends the choice by itself: the request is held until the user said yes (webtask-effect.js)
    async select(i, option, acts = {}) {
      const el = page.elements.find((e) => e.i === i);
      if (el.sendsItself && acts.effect && !(await acts.effect({ host: new URL(page.url).hostname, method: 'POST', path: '/look-list', navigation: true }))) return { refused: true };
      el.value = option;
      return { chosen: option };
    },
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

const run = async (page, llm, { ask = async () => ({ ok: true }), browser = fakeBrowser(page), ...more } = {}) => {
  const events = [];
  const result = await runTask({ task: 'Put the Studio plan into the basket and tell me what the basket shows.', browser, llm, ask, emit: (e) => events.push(e), ...more });
  return { result, events, browser, answer: events.find((e) => e.type === 'answer') };
};

// ------------------------------------------------------------------ W4 "nothing was sent" after a send
const form = () => ({ url: 'https://post.example/contact', text: 'Contact us', elements: [{ i: 1, role: 'button', label: 'Send', submits: true, form: true }] });
// the sentences of the Windows test, word for word
const SEEN_ON_WINDOWS = ['Nothing was submitted or sent.', 'No form was submitted and nothing was sent.', 'The look was saved for the colour Blue, and nothing was submitted or sent.'];

test('W4: the sentences of the Windows test do not reach the user after a send; the line of the app stays', async () => {
  for (const claim of SEEN_ON_WINDOWS) {
    const text = `The form of post.example is filled in for you. ${claim}`;
    // the model keeps the sentence, also when it is told
    const llm = script(['click', { element: 1 }], ['finish', { answer: text }], ['finish', { answer: text }]);
    const { result, answer, browser } = await run(form(), llm);
    assert.deepEqual(browser.clicks, [1], claim);
    assert.equal(llm.seen.length, 3, 'the model got one more try');
    assert.match(llm.seen[2], /Your answer says that nothing was sent, but in this task "Send" was done with the user's yes/);
    assert.doesNotMatch(answer.text, /nothing was|No form was|submitted/i, claim);
    assert.match(answer.text, /^The form of post\.example is filled in for you\./);
    assert.equal(result.answer, answer.text);
    assert.deepEqual(answer.facts.sent, ['Send'], 'the app says what was sent');
  }
  // the third one keeps the part that is a statement of its own
  const kept = script(['click', { element: 1 }], ['finish', { answer: SEEN_ON_WINDOWS[2] }], ['finish', { answer: SEEN_ON_WINDOWS[2] }]);
  assert.equal((await run(form(), kept)).answer.text, 'The look was saved for the colour Blue.');
  // an answer that is nothing but the claim
  const only = script(['click', { element: 1 }], ['finish', { answer: SEEN_ON_WINDOWS[0] }], ['finish', { answer: SEEN_ON_WINDOWS[0] }]);
  const bare = await run(form(), only);
  assert.equal(bare.answer.text, 'Done.');
  assert.deepEqual(bare.answer.facts.sent, ['Send']);
});

test('W4: "nothing else was sent" is true and stays; without a send the sentence is not touched', async () => {
  const fine = 'I sent your message with "Send". Nothing else was sent or submitted.';
  const llm = script(['click', { element: 1 }], ['finish', { answer: fine }]);
  const { answer } = await run(form(), llm);
  assert.equal(llm.seen.length, 2, 'no second try');
  assert.equal(answer.text, fine);
  assert.deepEqual(answer.facts.sent, ['Send']);
  // the user said no: nothing was sent, and the answer may say so
  const refused = script(['click', { element: 1 }], ['finish', { answer: 'Nothing was submitted or sent.' }]);
  const no = await run(form(), refused, { ask: async () => ({ ok: false }) });
  assert.equal(no.answer.text, 'Nothing was submitted or sent.');
  assert.equal(no.answer.facts, undefined);
  // a task that only read
  const read = script(['finish', { answer: 'No form was submitted and nothing was sent.' }]);
  assert.equal((await run(form(), read)).answer.text, 'No form was submitted and nothing was sent.');
});

test('W4: after the user worked in the window the sentence goes too: the task does not know it', async () => {
  const page = { url: 'https://post.example/login', text: 'Sign in', elements: [{ i: 1, role: 'textbox', label: 'Password', kind: 'password' }] };
  const claim = ['finish', { answer: 'You are on the sign-in page. Nothing was submitted or sent.' }];
  const { answer } = await run(page, script(['type_text', { element: 1, text: 'x' }], claim, claim));
  assert.equal(answer.text, 'You are on the sign-in page.');
  assert.equal(answer.facts.sent, 'unknown');
});

const CLAIMS = {
  en: ['Nothing was submitted or sent.', 'No form was submitted and nothing was sent.', 'Nothing has been sent.', 'I did not submit or send anything.', "I haven't sent anything.", 'No data was transmitted.'],
  de: ['Es wurde nichts abgesendet oder übermittelt.', 'Es wurde kein Formular abgeschickt.', 'Nichts wurde gesendet.', 'Es wurden keine Daten übermittelt.'],
  fr: ["Rien n'a été envoyé ni soumis.", "Aucun formulaire n'a été soumis.", "Je n'ai rien envoyé."],
  es: ['No se envió ni se presentó nada.', 'No se ha enviado ningún formulario.', 'Nada fue enviado.'],
  it: ['Non è stato inviato nulla.', 'Nessun modulo è stato inviato.', 'Non ho inviato niente.'],
  tr: ['Hiçbir şey gönderilmedi.', 'Hiçbir form gönderilmedi.', 'Herhangi bir veri iletilmedi.'],
  fa: ['\u0647\u06cc\u0686 \u0686\u06cc\u0632\u06cc \u0627\u0631\u0633\u0627\u0644 \u06cc\u0627 \u062b\u0628\u062a \u0646\u0634\u062f.', '\u0647\u06cc\u0686 \u0641\u0631\u0645\u06cc \u0627\u0631\u0633\u0627\u0644 \u0646\u0634\u062f\u0647 \u0627\u0633\u062a.', '\u0647\u06cc\u0686\u200c\u0686\u06cc\u0632 \u0627\u0631\u0633\u0627\u0644 \u0646\u0634\u062f.', '\u0647\u06cc\u0686 \u0641\u0631\u0645\u06cc \u062b\u0628\u062a \u0646\u0634\u062f \u0648 \u0686\u06cc\u0632\u06cc \u0627\u0631\u0633\u0627\u0644 \u0646\u0634\u062f.'],
  ar: ['\u0644\u0645 \u064a\u062a\u0645 \u0625\u0631\u0633\u0627\u0644 \u0623\u064a \u0634\u064a\u0621.', '\u0644\u0645 \u064a\u062a\u0645 \u062a\u0642\u062f\u064a\u0645 \u0623\u064a \u0646\u0645\u0648\u0630\u062c.', '\u0644\u0645 \u064a\u062a\u0645 \u0625\u0631\u0633\u0627\u0644 \u0623\u0648 \u062a\u0642\u062f\u064a\u0645 \u0623\u064a \u0634\u064a\u0621.'],
  zh: ['没有提交或发送任何内容。', '没有任何表单被提交。', '未提交任何表单。'],
  ja: ['何も送信されていません。', 'フォームは送信されていません。', '何も送信も提出もされていません。'],
};
const ELSE = {
  en: ['Nothing else was sent or submitted.', 'Apart from your message, nothing was sent.', 'I did not send anything else.'],
  de: ['Sonst wurde nichts gesendet.', 'Es wurde nichts weiter gesendet.', 'Darüber hinaus wurde nichts abgesendet.'],
  fr: ["Rien d'autre n'a été envoyé."],
  es: ['No se envió nada más.'],
  it: ["Non è stato inviato nient'altro."],
  tr: ['Başka hiçbir şey gönderilmedi.'],
  fa: ['\u0647\u06cc\u0686 \u0686\u06cc\u0632 \u062f\u06cc\u06af\u0631\u06cc \u0627\u0631\u0633\u0627\u0644 \u0646\u0634\u062f.'],
  ar: ['\u0644\u0645 \u064a\u062a\u0645 \u0625\u0631\u0633\u0627\u0644 \u0623\u064a \u0634\u064a\u0621 \u0622\u062e\u0631.'],
  zh: ['没有提交任何其他内容。'],
  ja: ['他には何も送信されていません。'],
};

test('W4: the claim is found and taken out in all ten languages; "nothing else was sent" is kept in all ten', () => {
  assert.deepEqual(Object.keys(CLAIMS).sort(), ['ar', 'de', 'en', 'es', 'fa', 'fr', 'it', 'ja', 'tr', 'zh']);
  assert.deepEqual(Object.keys(ELSE).sort(), Object.keys(CLAIMS).sort());
  for (const [code, list] of Object.entries(CLAIMS)) {
    for (const claim of list) {
      assert.ok(saysNothingSent(claim), `${code}: ${claim}`);
      assert.equal(withoutNothingSent(claim), '', `${code}: ${claim}`);
      assert.equal(withoutNothingSent(`Studio 12 €.\n${claim}\nTotal 12,00 €.`), 'Studio 12 €.\nTotal 12,00 €.', `${code}: ${claim}`);
    }
  }
  for (const [code, list] of Object.entries(ELSE)) {
    for (const fine of list) assert.equal(withoutNothingSent(fine), fine, `${code}: ${fine}`);
  }
  // what is not such a claim stays word for word
  for (const fine of ['I sent the form. The page says "Thank you".', 'Total: 4.90 € per month.\n\n- Plan: Studio\n- Period: monthly', 'The order was not placed yet: the page asks for a card.']) {
    assert.equal(withoutNothingSent(fine), fine);
  }
  // a list keeps its shape, and the other part of a sentence stays
  assert.equal(withoutNothingSent('**Basket**\n- Plan: Studio\n- Nothing was submitted or sent.\n- Total: 12 €'), '**Basket**\n- Plan: Studio\n- Total: 12 €');
  assert.equal(withoutNothingSent('I filled in the form, but nothing was sent.'), 'I filled in the form.');
  assert.equal(withoutNothingSent('Nothing was sent, and the basket shows Studio for 12 € per month.'), 'The basket shows Studio for 12 € per month.');
});

// ------------------------------------------------------------------ W2 an extra that is not in the basket
const PRINTPLUS_FA = 'PrintPlus (\u0627\u0631\u0633\u0627\u0644 \u0646\u0645\u0648\u0646\u0647\u0654 \u0686\u0627\u067e \u0628\u0647 \u062e\u0627\u0646\u0647) \u06f4\u066b\u06f9\u06f0 \u06cc\u0648\u0631\u0648 \u062f\u0631 \u0645\u0627\u0647';
const PRINTPLUS_DE = 'PrintPlus: Probedruck nach Hause (+4,90 € pro Monat)';
const shop = (label) => ({
  url: 'https://shop.example/basket',
  text: 'Basket: Studio 12 € per month.',
  elements: [{ i: 1, role: 'checkbox', label, checked: true }, { i: 2, role: 'radio', label: 'Pay monthly', checked: true }],
});
// the two answers of the Windows test, word for word in the part that matters
const WRONG_FA = [
  '\u062e\u0644\u0627\u0635\u0647\u0654 \u0633\u0628\u062f:\n- \u0637\u0631\u062d: Studio\n- \u0627\u0641\u0632\u0648\u0646\u0647: PrintPlus (\u0627\u0631\u0633\u0627\u0644 \u0646\u0645\u0648\u0646\u0647\u0654 \u0686\u0627\u067e \u0628\u0647 \u062e\u0627\u0646\u0647)\n- \u067e\u0631\u062f\u0627\u062e\u062a: \u0645\u0627\u0647\u0627\u0646\u0647',
  '\u0637\u0631\u062d Studio \u062f\u0631 \u0633\u0628\u062f \u0627\u0633\u062a. \u0627\u0641\u0632\u0648\u0646\u0647\u0654 PrintPlus (\u06f4\u066b\u06f9\u06f0 \u06cc\u0648\u0631\u0648 \u062f\u0631 \u0645\u0627\u0647) \u0646\u06cc\u0632 \u0628\u0647 \u0633\u0628\u062f \u0627\u0636\u0627\u0641\u0647 \u0634\u062f\u0647 \u0627\u0633\u062a. \u067e\u0631\u062f\u0627\u062e\u062a \u0645\u0627\u0647\u0627\u0646\u0647 \u0627\u0633\u062a.',
];
const RIGHT_FA = ['\u0637\u0631\u062d Studio \u062f\u0631 \u0633\u0628\u062f \u0627\u0633\u062a. \u0627\u0641\u0632\u0648\u0646\u0647\u0654 PrintPlus \u062f\u0631 \u0633\u0628\u062f \u0646\u06cc\u0633\u062a. \u067e\u0631\u062f\u0627\u062e\u062a \u0645\u0627\u0647\u0627\u0646\u0647 \u0627\u0633\u062a.', '\u062a\u06cc\u06a9 PrintPlus \u0631\u0627 \u0628\u0631\u062f\u0627\u0634\u062a\u0645\u061b \u0641\u0642\u0637 Studio \u062f\u0631 \u0633\u0628\u062f \u0627\u0633\u062a\u060c \u067e\u0631\u062f\u0627\u062e\u062a \u0645\u0627\u0647\u0627\u0646\u0647.', 'Studio\u060c \u067e\u0631\u062f\u0627\u062e\u062a \u0645\u0627\u0647\u0627\u0646\u0647\u060c \u06f1\u06f2 \u06cc\u0648\u0631\u0648.'];
const WRONG_DE = ['Im Warenkorb: Studio, monatlich.\nZusatz: PrintPlus (4,90 € pro Monat)', 'Studio liegt im Warenkorb, PrintPlus wurde ebenfalls hinzugefügt. Zahlung monatlich.'];
const RIGHT_DE = ['Im Warenkorb liegt Studio, monatlich. PrintPlus ist nicht enthalten.', 'Studio, monatlich. Die Seite hatte PrintPlus angekreuzt. Ich habe es entfernt.', 'Studio, monatlich, 12 €.'];

test('W2: an answer that lists an unticked extra as part of the basket is corrected by the app (Persian and German)', async () => {
  for (const [label, wrong] of [[PRINTPLUS_FA, WRONG_FA], [PRINTPLUS_DE, WRONG_DE]]) {
    for (const text of wrong) {
      const page = shop(label);
      // the model unticks the extra, and then lists it all the same, twice
      const llm = script(['click', { element: 1 }], ['finish', { answer: text }], ['finish', { answer: text }]);
      const { result, answer } = await run(page, llm);
      assert.equal(page.elements[0].checked, false, 'the extra is not in the basket');
      assert.match(llm.seen[1], /StarkLLM itself knows: "PrintPlus[^"]*" is NOT ticked on the page any more, so it is not in the basket/, 'the model is told before it answers');
      assert.equal(llm.seen.length, 3, `one more try: ${text}`);
      assert.match(llm.seen[2], /Your answer lists "PrintPlus[^"]*" as part of the basket, but on the page it is NOT ticked/);
      assert.equal(answer.facts.notIn.length, 1, text);
      assert.ok(answer.facts.notIn[0].startsWith('PrintPlus'), 'the app says under the answer that it is not in the basket');
      assert.deepEqual(result.facts.notIn, answer.facts.notIn);
      assert.equal(answer.facts.extras, undefined, 'and not that it is still ticked');
    }
  }
});

test('W2: a model that corrects itself, and an answer that is right, get no line of the app', async () => {
  // corrected in the second try
  const page = shop(PRINTPLUS_FA);
  const llm = script(['click', { element: 1 }], ['finish', { answer: WRONG_FA[1] }], ['finish', { answer: RIGHT_FA[0] }]);
  const fixed = await run(page, llm);
  assert.equal(llm.seen.length, 3);
  // (the Persian label has a word of sending in it, so its click was asked and is named as done with a yes: not new)
  assert.equal((fixed.answer.facts || {}).notIn, undefined);
  assert.equal(fixed.answer.text, RIGHT_FA[0]);
  for (const [label, right] of [[PRINTPLUS_FA, RIGHT_FA], [PRINTPLUS_DE, RIGHT_DE]]) {
    for (const text of right) {
      const good = script(['click', { element: 1 }], ['finish', { answer: text }]);
      const { answer } = await run(shop(label), good);
      assert.equal(good.seen.length, 2, `no second try: ${text}`);
      assert.equal((answer.facts || {}).notIn, undefined, text);
      if (label === PRINTPLUS_DE) assert.equal(answer.facts, undefined, text);
    }
  }
});

test('W2: an extra that is still ticked is not "not in the basket"; one that left the page counts only while the page does not list it', async () => {
  // still ticked and named: it is in the basket, the answer is right
  const kept = script(['finish', { answer: `Studio, monatlich. ${PRINTPLUS_DE} ist weiterhin angekreuzt.` }]);
  assert.equal((await run(shop(PRINTPLUS_DE), kept)).answer.facts, undefined);
  // unticked, then a summary page without the tick that lists the extra: the shop may have kept it, the app does not know
  const summary = { text: 'Summary: Studio 12 €, PrintPlus 4,90 €. Total 16,90 €', elements: [{ i: 5, role: 'link', label: 'Back' }] };
  const page = shop(PRINTPLUS_DE);
  page.elements.push({ i: 3, role: 'link', label: 'Summary', leadsTo: summary });
  const llm = script(['click', { element: 1 }], ['click', { element: 3 }], ['finish', { answer: WRONG_DE[0] }]);
  const listed = await run(page, llm);
  assert.equal(llm.seen.length, 3);
  assert.equal(listed.answer.facts, undefined);
  // the same with a summary that does not name it: the answer is held against the last look at the tick
  const silent = shop(PRINTPLUS_DE);
  silent.elements.push({ i: 3, role: 'link', label: 'Summary', leadsTo: { text: 'Summary: Studio 12 €. Total 12,00 €', elements: [{ i: 5, role: 'link', label: 'Back' }] } });
  const wrong = ['finish', { answer: WRONG_DE[0] }];
  const held = await run(silent, script(['click', { element: 1 }], ['click', { element: 3 }], wrong, wrong));
  assert.equal(held.answer.facts.notIn.length, 1);
});

test('W2: what counts as listing an extra', () => {
  for (const label of [PRINTPLUS_FA, PRINTPLUS_DE, 'Add PrintPlus – proofs sent to your home (+€4.90/month)']) {
    for (const text of [...WRONG_FA, ...WRONG_DE, 'The basket also includes PrintPlus.', 'Extras: PrintPlus']) assert.equal(saysIncluded(text, label), true, `${label} | ${text}`);
    for (const text of [...RIGHT_FA, ...RIGHT_DE, "PrintPlus isn't included.", 'PrintPlus was removed.', 'Without PrintPlus.', 'Studio is sent to your home.', 'PrintPlus \u062d\u0630\u0641 \u0634\u062f.']) assert.equal(saysIncluded(text, label), false, `${label} | ${text}`);
  }
});

// ------------------------------------------------------------------ W3 a list whose page sends the choice by itself
const look = () => ({
  url: 'https://shop.example/look',
  text: 'Choose the look of your shop',
  elements: [
    { i: 1, role: 'select', label: 'Colour Red Blue', value: 'Red', options: ['Red', 'Blue'], sendsItself: true },
    { i: 2, role: 'select', label: 'Size', value: 'Large', options: ['Small', 'Large'] },
    { i: 3, role: 'textbox', label: 'Shop name', value: 'Studio M' },
    { i: 4, role: 'textbox', label: 'Password', filled: true, kind: 'password' },
    { i: 5, role: 'searchbox', label: 'Search the site', value: 'x', search: true },
  ],
});

test('W3: the question before a list choice that sends by itself shows what will be sent, and no secret', async () => {
  const asked = [];
  const page = look();
  const llm = script(['select_option', { element: 1, option: 'blue' }], ['finish', { answer: 'The colour is Blue now.' }]);
  const { result, answer } = await run(page, llm, { ask: async (q) => { asked.push(q); return { ok: true }; } });
  assert.equal(asked.length, 1);
  assert.equal(asked[0].type, 'confirm');
  assert.equal(asked[0].extra.how, 'effect');
  assert.equal(asked[0].text, 'Colour Red Blue');
  // the new choice (the page still shows "Red"), the other fields of the page, the password only as "filled"
  assert.deepEqual(asked[0].extra.sends, [
    { label: 'Colour Red Blue', value: 'Blue' },
    { label: 'Size', value: 'Large' },
    { label: 'Shop name', value: 'Studio M' },
    { label: 'Password', filled: true },
  ]);
  assert.ok(!JSON.stringify(asked[0]).includes('Search the site'));
  assert.equal(result.status, 'done');
  assert.equal(page.elements[0].value, 'blue');
  assert.deepEqual(answer.facts.sent, ['Colour Red Blue'], 'and the app says afterwards that it was sent');
});

test('W3: a no sends nothing; a list that sends nothing asks nothing', async () => {
  const asked = [];
  const page = look();
  const llm = script(['select_option', { element: 1, option: 'Blue' }], ['finish', { answer: 'You did not allow the choice.' }]);
  const { answer } = await run(page, llm, { ask: async (q) => { asked.push(q); return { ok: false }; } });
  assert.equal(asked.length, 1);
  assert.equal(page.elements[0].value, 'Red');
  assert.equal(answer.facts, undefined);
  const quiet = [];
  const other = look();
  await run(other, script(['select_option', { element: 2, option: 'Small' }], ['finish', { answer: 'Small.' }]), { ask: async (q) => { quiet.push(q); return { ok: true }; } });
  assert.equal(quiet.length, 0);
  assert.equal(other.elements[1].value, 'Small');
});

test('W3: the fields that will be sent: the choice first when the page has many, long values shortened', () => {
  const many = { elements: Array.from({ length: 12 }, (_, k) => ({ i: k + 1, role: 'select', label: `List ${k + 1}`, value: `v${k + 1}`, options: ['a'] })) };
  const sends = willSend(many, [], { i: 11, value: 'x'.repeat(500) });
  assert.equal(sends.length, 8);
  assert.equal(sends[0].label, 'List 11');
  assert.equal(sends[0].value.length, 200);
  assert.deepEqual(willSend({ elements: [{ i: 1, role: 'select', label: 'Empty', value: '' }, { i: 2, role: 'select', label: 'Sort', value: 'Price', search: true }] }), []);
  assert.equal(optionOf({ options: ['Red', 'Dark blue'] }, ' BLUE '), 'Dark blue');
  assert.equal(optionOf({ options: ['Red', 'Blue'] }, 'red'), 'Red');
  assert.equal(optionOf({ options: ['Red'] }, 'Green'), 'Green');
});
