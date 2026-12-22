// The in-app help and the guided tour (2.8.1): parsing the help files, the search in every language, the hooks for
// Lucy and the support form, and the tour's storage and card position.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArticle, articlesFor, searchArticles, helpPassages, splitTopic, normalize, plainText } from '../src/utils/help.js';
import { TOUR_STEPS, markTourPending, tourDue, tourDone, tourSkipped, tourStep, cardPosition, runStorage } from '../src/utils/tour.js';

const HELP = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'help');
const features = JSON.parse(fs.readFileSync(path.join(HELP, 'features.json'), 'utf8'));
const filesOf = (lang) => Object.fromEntries(fs.readdirSync(path.join(HELP, lang)).map((f) => [`help/${lang}/${f}`, fs.readFileSync(path.join(HELP, lang, f), 'utf8')]));

const memory = () => { const m = new Map(); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k) }; };

test('a help file: front matter, body and the anchors of its headings', () => {
  const a = parseArticle('---\ntitle: Chat\nsummary: Ask.\nkeywords: ask, question\n---\n\nIntro.\n\n## Ask a question {#ask}\n\nText.\n\n### More {#more}\n');
  assert.equal(a.title, 'Chat');
  assert.deepEqual(a.keywords, ['ask', 'question']);
  assert.deepEqual(a.sections.map((s) => s.id), ['ask', 'more']);
  assert.equal(a.sections[0].title, 'Ask a question');
  assert.deepEqual(splitTopic('chat#ask'), { id: 'chat', anchor: 'ask' });
  assert.equal(plainText('## Ask {#ask}\n**Bold** [link](help:chat)'), 'Ask Bold link');
});

test('every language has every article, in the order of features.json, with a title', () => {
  for (const lang of features.languages) {
    const list = articlesFor({ ...filesOf('en'), ...filesOf(lang) }, lang, features.order);
    assert.deepEqual(list.map((a) => a.id), features.order, lang);
    for (const a of list) {
      assert.equal(a.lang, lang, `${lang}/${a.id} falls back to English`);
      assert.ok(a.title && a.summary && a.keywords.length, `${lang}/${a.id}`);
    }
  }
});

test('an article missing in a language is shown in English, never left out', () => {
  const files = { 'help/en/chat.md': '---\ntitle: Chat\nsummary: s\nkeywords: k\n---\nx', 'help/en/backup.md': '---\ntitle: Backup\nsummary: s\nkeywords: k\n---\nx', 'help/de/chat.md': '---\ntitle: Chat (de)\nsummary: s\nkeywords: k\n---\nx' };
  const list = articlesFor(files, 'de', ['chat', 'backup']);
  assert.deepEqual(list.map((a) => [a.id, a.lang]), [['chat', 'de'], ['backup', 'en']]);
});

test('the search finds articles in every language (also Persian with Arabic letter forms, and Chinese without spaces)', () => {
  const find = (lang, q) => searchArticles(articlesFor({ ...filesOf('en'), ...filesOf(lang) }, lang, features.order), q).map((a) => a.id);
  assert.equal(find('en', 'backup')[0], 'backup');
  assert.equal(find('en', 'privacy offline')[0], 'privacy');
  assert.equal(find('de', 'Sicherung').includes('backup'), true);
  assert.ok(find('zh', '备份').includes('backup'));
  const fa = articlesFor({ ...filesOf('en'), ...filesOf('fa') }, 'fa', features.order).find((a) => a.id === 'phone');
  const word = fa.title.split(/\s+/).find((w) => /\u06cc|\u06a9/.test(w));
  if (word) {
    // the same word typed with the Arabic yeh and kaf (an Arabic keyboard) is still found
    const arabicForms = word.replace(/\u06cc/g, '\u064a').replace(/\u06a9/g, '\u0643');
    assert.ok(find('fa', arabicForms).includes('phone'));
  }
  assert.equal(searchArticles([], '   '), null);
  assert.deepEqual(find('en', 'zzzqqq'), []);
  assert.equal(normalize('Ä'), 'a');
});

test('Lucy hook: passages from the help text only, with the article and anchor they come from', () => {
  const list = articlesFor(filesOf('en'), 'en', features.order);
  const p = helpPassages(list, 'How do I make a backup of my documents?');
  assert.ok(p.length > 0 && p.length <= 3);
  assert.ok(p.some((x) => x.topic.startsWith('backup')), JSON.stringify(p.map((x) => x.topic)));
  for (const x of p) assert.ok(x.text.length > 20 && !x.text.includes('{#'));
});

// the support form's payload: tests/helpLucy.test.mjs

test('the tour: eight steps, each with an existing help article', () => {
  assert.equal(TOUR_STEPS.length, 8);
  const en = articlesFor(filesOf('en'), 'en', features.order);
  for (const s of TOUR_STEPS) {
    const { id, anchor } = splitTopic(s.help);
    const a = en.find((x) => x.id === id);
    assert.ok(a, s.help);
    if (anchor) assert.ok(a.sections.some((x) => x.id === anchor), s.help);
  }
});

test('the tour opens after the first-start check until it is finished or switched off; Skip keeps it for next time', () => {
  const s = memory();
  assert.equal(tourDue(s), false); // an existing user: not by itself (Help > Start the tour again)
  markTourPending(s);
  assert.equal(tourDue(s), true);
  tourDone({}, s);
  assert.equal(tourDue(s), false);
  markTourPending(s);
  tourDone({ never: true }, s);
  markTourPending(s);
  assert.equal(tourDue(s), false); // "Don't show again" wins
  assert.equal(tourStep(0, 8, -1), 0);
  assert.equal(tourStep(7, 8, 1), 7);
  assert.equal(tourStep(3, 8, 1), 4);
});

test('Skip keeps the tour closed when the page reloads (a new language), not at the next start', () => {
  const s = memory();
  const run = memory();
  markTourPending(s);
  assert.equal(tourDue(s, run), true);
  tourSkipped(run);
  assert.equal(tourDue(s, run), false); // reload in the same run: the language was changed
  assert.equal(tourDue(s, memory()), true); // StarkLLM opened again
});

test('in the desktop app Skip lasts for the run: a new window of the same run keeps it closed, the next run not', () => {
  const s = memory();
  markTourPending(s);
  tourSkipped(runStorage('run-1', s));
  assert.equal(tourDue(s, runStorage('run-1', s)), false); // the window was closed and opened again from the Dock
  assert.equal(tourDue(s, runStorage('run-2', s)), true); // StarkLLM quit and opened again
  assert.equal(tourDue(s), true); // without the desktop app: the tab's own session storage, nothing skipped there
});

test('the card of a step stays inside the window: below, above, beside or centred', () => {
  const view = { width: 1000, height: 700 };
  const card = { width: 360, height: 200 };
  assert.equal(cardPosition({ left: 10, top: 10, width: 100, height: 30, right: 110, bottom: 40 }, card, view).placement, 'below');
  assert.equal(cardPosition({ left: 400, top: 600, width: 100, height: 40, right: 500, bottom: 640 }, card, view).placement, 'above');
  const side = cardPosition({ left: 0, top: 100, width: 200, height: 560, right: 200, bottom: 660 }, card, view);
  assert.equal(side.placement, 'side');
  assert.ok(side.left >= 200);
  assert.equal(cardPosition(null, card, view).placement, 'center');
  for (const r of [{ left: 950, top: 10, width: 40, height: 20, right: 990, bottom: 30 }, { left: 0, top: 0, width: 1000, height: 700, right: 1000, bottom: 700 }]) {
    const p = cardPosition(r, card, view);
    assert.ok(p.left >= 0 && p.left + card.width <= view.width && p.top >= 0 && p.top + card.height <= view.height, JSON.stringify(p));
  }
});

// Lucy's welcome after the tour (owner, 8 Dec 2026): it replaces her three-step guide on the first start
import { startWelcome, tourEndedForLucy, welcomeDue, dismissWelcome, guideDone, setGuideDone, setHidden, welcomeState } from '../src/utils/lucy.js';

test('Lucy: first start skips her old guide and greets once after the tour, whatever closed it', () => {
  for (const close of ['done', 'skip', 'never']) {
    const s = memory();
    startWelcome(s);
    assert.equal(guideDone(s), true, 'the three-step guide does not show next to the tour');
    assert.equal(welcomeDue(s), false, `not during the tour (${close})`);
    tourEndedForLucy(s);
    assert.equal(welcomeDue(s), true, close);
    dismissWelcome(s);
    assert.equal(welcomeDue(s), false);
    tourEndedForLucy(s); // the tour again, from the help
    startWelcome(s);
    assert.equal(welcomeDue(s), false, 'never again');
  }
});

test('Lucy: an existing user, or one who hid her, never gets the welcome', () => {
  const finished = memory();
  setGuideDone(true, finished);
  startWelcome(finished); tourEndedForLucy(finished);
  assert.equal(welcomeDue(finished), false);
  assert.equal(welcomeState(finished), '');
  const noState = memory();
  tourEndedForLucy(noState); // a replay of the tour without a first start
  assert.equal(welcomeDue(noState), false);
  const hidden = memory();
  startWelcome(hidden); tourEndedForLucy(hidden); setHidden(true, hidden);
  assert.equal(welcomeDue(hidden), false);
});

test('Lucy: her welcome is translated into every UI language, names ? and F1, and Persian writes the plain word for computer', () => {
  const key = 'Hi, I am Lucy, and I am here to help. Questions like “How do I…?” are answered in the help: press ? on any page, or F1. It works right here on this PC, without the internet.';
  const i18n = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src', 'i18n');
  for (const f of fs.readdirSync(i18n).filter((x) => x.endsWith('.json'))) {
    const text = JSON.parse(fs.readFileSync(path.join(i18n, f), 'utf8'))[key];
    assert.ok(text && text.includes('F1') && text.includes('?') && text.includes('Lucy'), f);
    if (f === 'fa.json') assert.ok(text.includes(String.fromCharCode(0x631, 0x627, 0x6cc, 0x627, 0x646, 0x647)), 'fa: the word for computer');
  }
});
