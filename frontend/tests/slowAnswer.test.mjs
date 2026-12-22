// An answer that takes too long on a slow computer is not lost, and the chat says what helps (utils/slowAnswer.js).
// Small PC (8 GB, no graphics card), December 2026: the chat said "*[Response timed out]*" and "You stopped this answer."
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { SLOW_NOTE, SLOW_CUT_NOTE, TOO_SLOW, endedTooSlow, slowNote, tookTooLong } from '../src/utils/slowAnswer.js';
import { answerEnd, createAnswers, patchTurn } from '../src/utils/chatTurn.js';
import { streamAnswer } from '../src/utils/streamStatus.js';

const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');
const I18N = new URL('../src/i18n/', import.meta.url);
const LANGUAGES = readdirSync(I18N).filter((f) => /^[a-z]{2}\.json$/.test(f)).map((f) => f.replace('.json', ''));
const texts = (code) => JSON.parse(readFileSync(new URL(`${code}.json`, I18N), 'utf8'));

test('the page\'s own wait keeps what was written and says that it is cut off', () => {
  const t = (s) => `<${s}>`;
  const cut = { text: 'The deadline is ' };
  assert.equal(slowNote(cut, t), `<${SLOW_CUT_NOTE}>`);
  assert.equal(cut.tooSlow, true);
  const none = { text: '  ' };
  assert.equal(slowNote(none, t), `<${SLOW_NOTE}>`);
  assert.equal(none.tooSlow, true);
});

test('stopped by the page as too slow: the text and the note stay, and it is not called "You stopped this answer."', async () => {
  const shown = [];
  const answers = createAnswers({
    stop: async () => null, // the engine did not say what it stored
    onStopped: (answer, stored) => shown.push({
      status: 'stopped', tooSlow: Boolean(answer.tooSlow),
      content: (stored && stored.content) || [answer.text, answer.note].filter(Boolean).join('\n\n'),
    }),
    onChange: () => {},
  });
  const answer = answers.begin({ chatId: 7, view: 1 });
  answer.text = 'The deadline is';
  await answers.stop(answer, slowNote(answer, (s) => s));
  assert.deepEqual(shown, [{ status: 'stopped', tooSlow: true, content: `The deadline is\n\n${SLOW_CUT_NOTE}` }]);
  const msg = patchTurn([{ role: 'assistant', turnId: 't', content: '' }], 't', shown[0])[0];
  assert.equal(answerEnd(msg), null);
  assert.equal(answerEnd({ ...msg, tooSlow: false }), 'stopped');
  assert.equal(tookTooLong(msg), true);
});

test('the engine says "too_slow" with a status note: the Model Hub is offered, and it is no answer of the model', () => {
  const add = streamAnswer();
  const { text, status } = add('The deadline is \u001e{"status":"too_slow"}\u001e\n\nThe answer took too long.');
  assert.equal(status, TOO_SLOW);
  assert.equal(text, 'The deadline is \n\nThe answer took too long.');
  assert.equal(tookTooLong({ role: 'assistant', content: text, streamStatus: status }), true);
  assert.equal(endedTooSlow(status), true);
  assert.equal(endedTooSlow('model_loading'), false);
  assert.equal(tookTooLong({ role: 'assistant', content: 'Hello', streamStatus: 'model_loading' }), false);
  assert.equal(tookTooLong({ role: 'assistant', content: 'Hello' }), false);
  assert.equal(tookTooLong({ role: 'user', content: 'Hello', tooSlow: true }), false);
});

test('both notes exist in every language of the interface, and are the words the engine uses', () => {
  const py = read('../../backend/app/services/slow_answer.py');
  const engine = {};
  for (const m of py.matchAll(/"([a-z]{2})": \{NONE: ("(?:[^"\\]|\\.)*"),\s+CUT: ("(?:[^"\\]|\\.)*")\}/g)) {
    engine[m[1]] = { none: JSON.parse(m[2]), cut: JSON.parse(m[3]) };
  }
  assert.deepEqual(engine.en, { none: SLOW_NOTE, cut: SLOW_CUT_NOTE });
  assert.deepEqual(Object.keys(engine).sort(), ['en', ...LANGUAGES].sort());
  for (const code of LANGUAGES) {
    const own = texts(code);
    assert.equal(own[SLOW_NOTE], engine[code].none, code);
    assert.equal(own[SLOW_CUT_NOTE], engine[code].cut, code);
    assert.ok(own['Open StarkLLM Model Hub'], code);
  }
});

test('the page uses it: no English "Response timed out" any more, and a button to the Model Hub', () => {
  const app = read('../src/App.jsx');
  assert.doesNotMatch(app, /Response timed out/);
  assert.match(app, /answers\.stop\(answer, slowNote\(answer, t\)\)/);
  assert.match(app, /tooSlow: Boolean\(answer\.tooSlow\)/);
  assert.match(app, /!endedTooSlow\(streamStatus\)/);
  assert.match(app, /onOpenModelHub=\{\(\) => setShowModelHub\(true\)\}/);
  const area = read('../src/components/ChatArea.jsx');
  assert.match(area, /tookTooLong\(msg\) && <button[^>]*onClick=\{onOpenModelHub\}>\{t\('Open StarkLLM Model Hub'\)\}/);
});
