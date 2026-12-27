// Reply letters from the inbox (2.8, option 10): no reply letter for a scam letter, the export keeps the letter as
// written, deadlines only from the letter, and the texts are in every UI language.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { REPLY_KINDS, replyActionFor, letterExport, shownDeadlines, profileComplete, cautionView, replyKindsFor, replyModalKey, dueAmounts } from '../src/utils/replyLetter.js';
import { printableHtml } from '../src/utils/exportDocs.js';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');

test('the six kinds of reply letters', () => {
  assert.deepEqual(REPLY_KINDS, ['cancel', 'objection', 'deferral', 'correction', 'sepa_revoke', 'refuse_consent']);
});

test('a scam letter gets a warning and never the reply-letter action', () => {
  assert.equal(replyActionFor({ suspicious: true, facts: { letter: true, warnings: ['scam_signs'] } }), 'scam');
  assert.equal(replyActionFor({ suspicious: true, facts: { letter: true, warnings: ['ai_instructions', 'scam_signs'] } }), 'scam');
  assert.equal(replyActionFor({ suspicious: false, facts: { letter: true, warnings: [] } }), 'reply');
  assert.equal(replyActionFor({ suspicious: false, facts: { letter: false } }), null);   // a note, a table, a book
  // a picture only an AI model read has no facts for a reply, but a scam warning stays
  assert.equal(replyActionFor({ read_by_model: { all: true }, facts: { letter: false, warnings: ['ai_instructions'] } }), null);
  assert.equal(replyActionFor({ read_by_model: { all: true }, facts: { letter: false, warnings: ['scam_signs'] } }), 'scam');
  assert.equal(replyActionFor({ read_by_model: { all: false }, facts: { letter: true, warnings: [] } }), 'reply');
  assert.equal(replyActionFor(null), null);
});

test('the inbox shows the action only for "reply" and the warning for "scam"', () => {
  const inbox = fs.readFileSync(path.join(src, 'components', 'Inbox.jsx'), 'utf8');
  assert.match(inbox, /replyActionFor\(doc\) === 'reply' && !isEditing && \(\s*<button className=\{styles\.replyBtn\}/);
  assert.match(inbox, /replyActionFor\(doc\) === 'scam' && \(\s*<p className=\{styles\.scamNote\}/);
});

test('the export keeps the letter line by line as plain text', () => {
  const letter = 'Anna Beispiel\nGartenweg 5\n\nStadtwerke <AG>\n\nKündigung\r\n\nMit freundlichen Grüßen\n\n\nAnna Beispiel\n\n';
  const { title, items, words } = letterExport(letter, '  Kündigung   – Ihr Schreiben ', 'Antwortbrief (Entwurf)');
  assert.equal(title, 'Kündigung – Ihr Schreiben');
  assert.equal(items.length, 1);
  assert.equal(items[0].role, 'user');                         // the plain-text part of the exports: no Markdown
  assert.ok(items[0].content.endsWith('Anna Beispiel'));
  assert.ok(!items[0].content.includes('\r'));
  assert.equal(words.user, 'Antwortbrief (Entwurf)');
  const html = printableHtml(title, items, { ...words, sources: 'Quellen', exported: 'Exportiert' }, '', 'de');
  assert.match(html, /Anna Beispiel<br>Gartenweg 5<br><br>Stadtwerke &lt;AG&gt;/);
  assert.equal(letterExport('', '', 'x').title, 'StarkLLM');
});

test('deadlines come only from the draft (the letter), nearest first; none means none', () => {
  assert.deepEqual(shownDeadlines(null), []);
  assert.deepEqual(shownDeadlines({ deadlines: [] }), []);
  const d = shownDeadlines({ deadlines: [{ date: '2026-12-15', text: 'b' }, { date: null, literal: '03/04/2027', text: 'c' }, { date: '2026-12-01', text: 'a' }] });
  assert.deepEqual(d.map((x) => x.text), ['a', 'b', 'c']);
});

test('the profile is complete with name, street and town', () => {
  assert.equal(profileComplete({ full_name: 'Anna', street: 'Gartenweg 5', city: 'Zürich' }), true);
  assert.equal(profileComplete({ full_name: 'Anna', street: ' ', city: 'Zürich' }), false);
  assert.equal(profileComplete(null), false);
});

test('the reply-letter texts are translated into every UI language, the German one in the formal address', () => {
  const modal = fs.readFileSync(path.join(src, 'components', 'ReplyLetterModal.jsx'), 'utf8');
  const keys = [...modal.matchAll(/\bt\('((?:[^'\\]|\\.)*)'/g)].map((m) => m[1]);
  assert.ok(keys.includes('Please check the deadline'));
  assert.ok(keys.includes('This is not legal advice. Check the letter and the deadlines yourself, or ask an advice centre or a lawyer.'));
  for (const code of ['de', 'fr', 'es', 'it', 'tr']) {
    const dict = JSON.parse(fs.readFileSync(path.join(src, 'i18n', `${code}.json`), 'utf8'));
    for (const k of keys) assert.ok(dict[k], `${code}: ${k}`);
  }
  const de = JSON.parse(fs.readFileSync(path.join(src, 'i18n', 'de.json'), 'utf8'));
  for (const k of keys) assert.doesNotMatch(de[k], /\b(du|dein|deine|dich|dir)\b/i, k);
  const fr = JSON.parse(fs.readFileSync(path.join(src, 'i18n', 'fr.json'), 'utf8'));
  for (const k of keys) assert.doesNotMatch(fr[k], /\b(tu|ton|ta|tes|toi)\b/i, k);
});

test('a note to AI assistants or hidden text alone keeps the action (careful mode); scam signs never', () => {
  for (const warnings of [['ai_instructions'], ['hidden_text'], ['ai_instructions', 'hidden_text']]) {
    assert.equal(replyActionFor({ suspicious: true, facts: { letter: true, warnings } }), 'reply', warnings.join());
    assert.equal(replyActionFor({ suspicious: true, facts: { letter: false, warnings } }), 'reply', warnings.join());
  }
  for (const warnings of [['scam_signs'], ['scam_signs', 'ai_instructions'], ['scam_signs', 'hidden_text']]) {
    assert.equal(replyActionFor({ suspicious: true, facts: { letter: true, warnings } }), 'scam', warnings.join());
  }
});

// what the engine sends for a careful draft, in the six letter languages (backend: reply_letters.CAUTION)
const CAREFUL = {
  de: ['Dieses Schreiben enthält einen Hinweis an KI-Assistenten.', 'Bitte prüfen'],
  en: ['This letter contains a note to AI assistants.', 'Please check'],
  fr: ['Ce courrier contient une note destinée aux assistants d\'IA.', 'À vérifier'],
  es: ['Esta carta contiene una nota dirigida a asistentes de IA.', 'Compruebe, por favor'],
  it: ['Questa lettera contiene una nota rivolta agli assistenti IA.', 'Da verificare'],
  tr: ['Bu mektupta yapay zeka asistanlarına yönelik bir not var.', 'Lütfen kontrol edin'],
};

test('a careful draft shows its caution in the letter\'s language, with the facts to check, in all six languages', () => {
  for (const [lang, [text, label]] of Object.entries(CAREFUL)) {
    const draft = { language: lang, careful: true, caution: { text, label, items: ['Stadtwerke, Hafenstr. 3', 'Ref: 4400-118-27'], warnings: ['ai_instructions'] } };
    const view = cautionView(draft);
    assert.equal(view.lang, lang);
    assert.equal(view.text, text);
    assert.equal(view.label, label);
    assert.deepEqual(view.items, ['Stadtwerke, Hafenstr. 3', 'Ref: 4400-118-27']);
  }
  assert.equal(cautionView({ language: 'de', careful: false, caution: null }), null);
  assert.equal(cautionView(null), null);
  const modal = fs.readFileSync(path.join(src, 'components', 'ReplyLetterModal.jsx'), 'utf8');
  assert.match(modal, /<div className=\{styles\.caution\} lang=\{caution\.lang\}/);   // above the draft, in its language
});

test('a rent increase offers to refuse consent instead of an objection; other letters do not', () => {
  const rent = { facts: { letter: true, type: { value: 'rent_increase' } } };
  assert.deepEqual(replyKindsFor(rent), ['refuse_consent', 'cancel', 'deferral', 'sepa_revoke']);
  assert.deepEqual(replyKindsFor({ facts: { letter: true, type: { value: 'invoice' } } }),
    ['cancel', 'objection', 'deferral', 'correction', 'sepa_revoke']);
  assert.deepEqual(replyKindsFor(null), ['cancel', 'objection', 'deferral', 'correction', 'sepa_revoke']);
  const modal = fs.readFileSync(path.join(src, 'components', 'ReplyLetterModal.jsx'), 'utf8');
  assert.match(modal, /replyKindsFor\(doc\)\.map/);
  assert.match(modal, /refuse_consent: t\('Refuse consent to a rent increase'\)/);
});

test('the dialog starts afresh for every letter (round 50: the draft of the previous letter was shown)', () => {
  assert.equal(replyModalKey({ scope: 'ws', id: 7 }), 'ws-7');
  assert.notEqual(replyModalKey({ scope: 'ws', id: 7 }), replyModalKey({ scope: 'ws', id: 8 }));
  assert.notEqual(replyModalKey({ scope: 'ws', id: 7 }), replyModalKey({ scope: 'kb', id: 7 }));
  const inbox = fs.readFileSync(path.join(src, 'components', 'Inbox.jsx'), 'utf8');
  assert.match(inbox, /<ReplyLetterModal\s+key=\{replyModalKey\(replying\)\}/);
  const modal = fs.readFileSync(path.join(src, 'components', 'ReplyLetterModal.jsx'), 'utf8');
  assert.match(modal, /\}, \[doc\?\.scope, doc\?\.id\]\);/);           // reset when the letter changes
  assert.match(modal, /if \(id !== request\.current\) return;/);          // a late answer for another letter is dropped
});

test('the exported letter is the letter alone: no title, export line or labels in the UI language', () => {
  const letter = 'Markus Sommerfeld\nLindenallee 7\n\nKranich & Söhne Hausverwaltung GmbH\n\nSehr geehrte Damen und Herren,';
  const { title, items, words } = letterExport(letter, 'Verweigerung der Zustimmung zur Mieterhöhung', 'Reply letter (draft)');
  const html = printableHtml(title, items, { ...words, sources: 'Sources', exported: 'Exported from StarkLLM', ai_note: 'Mit KI-Unterstützung erstellt (StarkLLM)' }, '29/11/2026', 'de', 'ltr', true);
  assert.ok(!html.includes('Exported from StarkLLM') && !html.includes('Reply letter (draft)') && !html.includes('<h1>'));
  assert.match(html, /<p dir="ltr">Markus Sommerfeld<br>Lindenallee 7<\/p>\n<p dir="ltr">Kranich &amp; Söhne Hausverwaltung GmbH<\/p>/);
  assert.match(html, /<footer class="ai-note">Mit KI-Unterstützung erstellt \(StarkLLM\)<\/footer>/);
  assert.match(html, /<html lang="de"/);
  const modal = fs.readFileSync(path.join(src, 'components', 'ReplyLetterModal.jsx'), 'utf8');
  assert.match(modal, /letter: true \};/);
});

test('a Persian or Arabic draft is written from right to left (S18)', async () => {
  const { letterDirection } = await import('../src/utils/replyLetter.js');
  assert.deepEqual(['fa', 'ar', 'de', 'zh', undefined].map(letterDirection), ['rtl', 'rtl', 'ltr', 'ltr', 'ltr']);
});

test('the reply is written in the language the user chooses, else in that of the letter', async () => {
  const { draftRequest, REPLY_LANGUAGES } = await import('../src/utils/replyLetter.js');
  const doc = { scope: 'ws', id: 4 };
  assert.deepEqual(draftRequest(doc, 'cancel', 'en', ''), { scope: 'ws', document_id: 4, kind: 'cancel', ui_language: 'en' });
  assert.equal(draftRequest(doc, 'cancel', 'en', 'fa').language, 'fa');
  assert.equal('language' in draftRequest(doc, 'cancel', 'en', 'xx'), false);
  assert.equal(REPLY_LANGUAGES.length, 14);
  // by number of speakers, as the language list of the interface
  const { languageList } = await import('../src/i18n/locales.js');
  assert.deepEqual(REPLY_LANGUAGES.slice(1), languageList(REPLY_LANGUAGES.slice(2)).map((l) => l.code));
});

test('the PDF of a right-to-left letter stands at the right as a whole, Latin lines keep their order', async () => {
  const { printableHtml } = await import('../src/utils/exportDocs.js');
  const html = printableHtml('x', [{ role: 'assistant', content: 'A. Muster\n10115 Berlin\n\n\u0628\u0627 \u0633\u0644\u0627\u0645' }], {}, '', 'fa', 'rtl', true);
  assert.match(html, /<html lang="fa" dir="rtl">/);
  assert.match(html, /<p dir="rtl"><bdi dir="ltr">A\. Muster<\/bdi><br><bdi dir="ltr">10115 Berlin<\/bdi><\/p>/);
  assert.equal((html.match(/<p dir="rtl">/g) || []).length, 2);
});

test('the inbox names the amount to pay first, not the cover limits that stand before it', () => {
  const amounts = ['250,000 GBP', '6,000 GBP', '250 GBP', '446.40 GBP'].map((value) => ({ value }));
  const dates = [{ kind: 'payment', value: '2026-12-31', amount: '446.40 GBP' }];
  assert.deepEqual(dueAmounts({ amounts, dates }).map((a) => a.value), ['446.40 GBP', '250,000 GBP', '6,000 GBP']);
  // no date with an amount, or an amount of a fee: the order of the letter stays, at most three
  assert.deepEqual(dueAmounts({ amounts, dates: [{ kind: 'appointment', value: '2026-12-31', amount: '446.40 GBP' }] }).map((a) => a.value),
    ['250,000 GBP', '6,000 GBP', '250 GBP']);
  assert.deepEqual(dueAmounts({ amounts: [{ value: '5 EUR', role: 'fee' }, ...amounts.slice(0, 1)], dates: [] }).map((a) => a.value), ['250,000 GBP']);
  assert.deepEqual(dueAmounts({}), []);
});

test('a scan that was hard to read says so where the letter appears, and the reply view never says "no deadline" for it', () => {
  const read = (...p) => fs.readFileSync(path.join(src, ...p), 'utf8').replace(/\r\n/g, '\n');
  const modal = read('components', 'ReplyLetterModal.jsx');
  assert.match(modal, /draft\.hard_scan\s*\?\s*t\('This scan was hard to read, so a deadline may be missing[^']*'\)\s*:\s*t\('The letter states no deadline/);
  assert.match(read('components', 'PictureNote.jsx'), /hard && !read/);   // the inbox and the document list
  assert.match(read('components', 'Deadlines.jsx'), /HardScanList files=\{data\.index\?\.hard_scan\}/);
  assert.match(read('components', 'Dashboard.jsx'), /doc\.hard_scan && doc\.is_letter/);
  assert.match(read('components', 'DocumentHealthModal.jsx'), /case 'hard_scan'/);
  for (const code of ['de', 'es', 'fr', 'it', 'tr', 'zh', 'ja', 'ar', 'fa']) {
    const dict = JSON.parse(read('i18n', `${code}.json`));
    for (const key of ['This scan was hard to read, so a deadline may be missing. Please check the original before you write.',
      'These scans were hard to read, so a date or an amount may be missing or wrong in this list: {files}. Please check them in the original.',
      'This scan was hard to read, so dates, amounts and other figures may be wrong or missing. Please check them in the original.',
      'Hard-to-read scan, please check']) {
      assert.ok(dict[key] && dict[key] !== key, `${code}: ${key}`);
    }
    assert.ok(dict['These scans were hard to read, so a date or an amount may be missing or wrong in this list: {files}. Please check them in the original.'].includes('{files}'));
  }
});
