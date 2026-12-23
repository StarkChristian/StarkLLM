// Lucy answers "how do I ...?" from the in-app help only (2.8.1): every UI language finds the article that answers a
// question and says so when the help has nothing; the support form sends exactly what it shows.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { articlesFor, lucyFind, helpPassages, questionTerms, supportRequest, DIAGNOSTIC_KEYS } from '../src/utils/help.js';
import { answerState, diagnosticsList } from '../src/utils/support.js';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const HELP = path.join(HERE, '..', 'help');
const features = JSON.parse(fs.readFileSync(path.join(HELP, 'features.json'), 'utf8'));
const questions = JSON.parse(fs.readFileSync(path.join(HERE, 'fixtures', 'help-questions.json'), 'utf8'));
const filesOf = (lang) => Object.fromEntries(fs.readdirSync(path.join(HELP, lang)).map((f) => [`help/${lang}/${f}`, fs.readFileSync(path.join(HELP, lang, f), 'utf8')]));
const articles = (lang) => articlesFor({ ...filesOf('en'), ...filesOf(lang) }, lang, features.order);

test('every UI language has questions for Lucy', () => {
  for (const lang of features.languages) {
    assert.ok(Array.isArray(questions[lang]) && questions[lang].length >= 5, lang);
    assert.ok(questions[lang].some(([, a]) => a === null), `${lang}: a question the help does not answer`);
  }
});

for (const lang of features.languages) {
  test(`Lucy finds the article that answers, or says that nothing matches (${lang})`, () => {
    const list = articles(lang);
    for (const [q, expected] of questions[lang]) {
      const r = lucyFind(list, q);
      if (expected === null) {
        assert.equal(r.found, false, `${lang}: "${q}" is not in the help, found ${r.passages[0]?.topic}`);
      } else {
        assert.ok(r.found, `${lang}: "${q}" not found`);
        assert.equal(r.passages[0].topic.split('#')[0], expected, `${lang}: "${q}" -> ${r.passages.map((p) => p.topic)}`);
        for (const p of r.passages) {
          assert.ok(p.markdown && p.text && !p.text.includes('{#'), `${lang}: ${p.topic}`);
          assert.ok(list.some((a) => a.id === p.topic.split('#')[0]), `${lang}: ${p.topic} is an article`);
        }
      }
    }
  });
}

test('only the help: the passages are sections of the help files, nothing else', () => {
  const list = articles('en');
  const p = helpPassages(list, 'How do I make a backup of my documents?');
  assert.ok(p.length > 0 && p.length <= 3);
  for (const x of p) {
    assert.deepEqual(Object.keys(x), ['topic', 'title', 'text']);
    const article = list.find((a) => a.id === x.topic.split('#')[0]);
    assert.ok(article.title && x.title.startsWith(article.title));
  }
  assert.deepEqual(lucyFind(list, '   ').passages, []);
  assert.equal(lucyFind(list, 'how do I').found, false);    // only question words: nothing to look for
  assert.equal(lucyFind([], 'backup').found, false);
});

test('question words, Persian endings and Chinese seams are not search terms', () => {
  assert.deepEqual(questionTerms('How do I make a backup?').map((t) => t.word), ['backup']);
  assert.deepEqual(questionTerms('Wie kann ich meine Daten sichern?').map((t) => t.word), ['daten', 'sichern']);
  // "daadehaayam" (my data): the plural ending after the half space is no word of its own
  const fa = '\u062f\u0627\u062f\u0647\u200c\u0647\u0627\u06cc\u0645';
  assert.deepEqual(questionTerms(fa).map((t) => t.word), ['\u062f\u0627\u062f\u0647']);
  assert.deepEqual(questionTerms('如何备份').map((t) => t.term), ['何备', '备份']);
});

test('Lucy\'s answer: the local model\'s text, or the help itself when the model has no answer', () => {
  const passages = [{ topic: 'backup', title: 'Backup', text: 't', markdown: 'm' }];
  assert.deepEqual(answerState({ found: true, passages }, 'Open **Settings**.'), { kind: 'answer', text: 'Open **Settings**.', passages });
  assert.deepEqual(answerState({ found: true, passages }, 'NO_ANSWER'), { kind: 'passages', text: '', passages });
  assert.deepEqual(answerState({ found: true, passages }, ''), { kind: 'passages', text: '', passages });
  assert.deepEqual(answerState({ found: false, passages }, 'Open it.'), { kind: 'none', text: '', passages });
  // a question about the app itself ("Who made you?") is answered from its facts, also without a section of the help
  assert.deepEqual(answerState({ found: false, passages: [] }, 'StarkLLM was made by Christian Stark.'),
    { kind: 'answer', text: 'StarkLLM was made by Christian Stark.', passages: [] });
  assert.deepEqual(answerState({ found: false, passages: [] }, 'NO_ANSWER'), { kind: 'none', text: '', passages: [] });
  assert.deepEqual(answerState({ found: false, passages: [] }, ''), { kind: 'none', text: '', passages: [] });
});

test('support form: exactly what is sent, technical details only when ticked, nothing in Offline or Confidential', () => {
  const base = { kind: 'question', message: '  How do I move to a new PC?  ', email: 'me@example.org', language: 'de' };
  const diagnostics = { app_version: '2.8.1', platform: 'Windows', model: 'qwen3:8b', documents: 'secret' };
  assert.deepEqual(supportRequest({ ...base, diagnostics }), {
    allowed: true, reason: '',
    payload: { kind: 'question', message: 'How do I move to a new PC?', email: 'me@example.org', language: 'de' },
  });
  const ticked = supportRequest({ ...base, diagnostics, includeDiagnostics: true }).payload;
  assert.deepEqual(ticked.diagnostics, { app_version: '2.8.1', platform: 'Windows', model: 'qwen3:8b' });
  assert.deepEqual(Object.keys(ticked), ['kind', 'message', 'email', 'language', 'diagnostics']);
  for (const level of ['offline', 'confidential']) {
    assert.deepEqual(supportRequest({ ...base, level }), { allowed: false, reason: level, payload: null });
  }
  assert.equal(supportRequest({ ...base, message: '  ' }).reason, 'empty');
  assert.equal(supportRequest({ ...base, message: 'Hi there' }).reason, 'short');
  assert.equal(supportRequest({ ...base, message: 'x'.repeat(4001) }).reason, 'long');
  assert.equal(supportRequest({ ...base, email: '' }).reason, 'email');          // a question needs an address
  assert.equal(supportRequest({ ...base, email: 'me@' }).reason, 'email');
  const idea = supportRequest({ ...base, kind: 'suggestion', email: '' });       // a suggestion does not
  assert.equal(idea.allowed, true);
  assert.equal('email' in idea.payload, false);
});

test('the technical details the form lists are the ones the engine accepts', () => {
  const engine = fs.readFileSync(path.join(HERE, '..', '..', 'backend', 'app', 'services', 'help_support.py'), 'utf8');
  const keys = [...engine.match(/DIAGNOSTIC_KEYS = \(([^)]*)\)/)[1].matchAll(/"(\w+)"/g)].map((m) => m[1]);
  assert.deepEqual(keys, DIAGNOSTIC_KEYS);
  const rows = diagnosticsList({ app_version: '2.8.1', platform: 'Windows', desktop_app: true, ui_language: 'de', privacy_level: 'connected', model: 'qwen3:8b' });
  assert.deepEqual(rows.map((r) => r.key), DIAGNOSTIC_KEYS);
  assert.ok(rows.every((r) => r.key && String(r.value)));
});
