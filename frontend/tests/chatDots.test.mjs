// The dots at the side of the chat and their list (issue #711): which questions there are, what is drawn, what is found.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  MIN_QUESTIONS, dotForKey, dotScale, dotsThatFit, findQuestions, firstAround, firstShowing, foundLine, isPinnedQuestion, keepFirst,
  previewText, questionAt, questionsOf, searchForm,
} from '../src/utils/chatDots.js';

const HEADINGS = ['Result of the tool {tool}:'];
const chat = (n) => Array.from({ length: n }, (_, i) => [
  { id: 2 * i + 1, role: 'user', content: `Question ${i + 1}` }, { id: 2 * i + 2, role: 'assistant', content: `Answer **${i + 1}**` },
]).flat();
const read = (path) => readFileSync(new URL(`../src/${path}`, import.meta.url), 'utf8');

test('one dot for each question, with the place of its answer', () => {
  const items = questionsOf(chat(3), HEADINGS, []);
  assert.deepEqual(items.map((i) => [i.index, i.answer]), [[0, 1], [2, 3], [4, 5]]);
  assert.equal(new Set(items.map((i) => i.key)).size, 3);
  assert.equal(MIN_QUESTIONS, 3);
});

test('what a tool gave back is no question', () => {
  const call = '```tool_call\n{"tool":"calendar"}\n```';
  const messages = [{ id: 1, role: 'user', content: 'When?' }, { id: 2, role: 'assistant', content: call },
    { id: 3, role: 'user', content: 'Result of the tool calendar:\n\n{"ok":true}' }, { id: 4, role: 'assistant', content: 'Done' }];
  assert.equal(questionsOf(messages, HEADINGS, []).length, 1);
});

test('a growing answer gives the same list back, so the dots are not drawn again', () => {
  const messages = [...chat(3), { role: 'user', content: 'New', turnId: 'x' }, { role: 'assistant', content: '', turnId: 'x-a' }];
  const before = questionsOf(messages, HEADINGS, []);
  const grown = [...messages.slice(0, -1), { ...messages.at(-1), content: 'One more word' }];
  assert.equal(questionsOf(grown, HEADINGS, before), before);
  assert.notEqual(questionsOf([...grown, { id: 99, role: 'user', content: 'Next' }], HEADINGS, before), before);
});

test('the preview is plain text, short, also for a very long answer', () => {
  assert.equal(previewText({ role: 'assistant', content: '# Title\n\n**Pay** [here](https://example.com)' }).includes('*'), false);
  assert.ok(previewText({ role: 'assistant', content: 'word '.repeat(50000) }).length <= 222);
  assert.equal(previewText(undefined), '');
  // text only: nothing of the dots puts HTML into the page
  for (const f of ['components/ChatDots.jsx', 'components/QuestionList.jsx']) assert.doesNotMatch(read(f), /dangerouslySetInnerHTML|innerHTML/);
});

test('a question is pinned when it or its answer is pinned', () => {
  const [a, b, c] = questionsOf(chat(3), HEADINGS, []);
  const pins = new Set([1, 4]);
  assert.deepEqual([a, b, c].map((i) => isPinnedQuestion(i, pins)), [true, true, false]);
});

test('only the dots that fit are drawn, around the question of the reader', () => {
  assert.equal(dotsThatFit(600, 10), 10);
  const fit = dotsThatFit(600, 500);
  assert.ok(fit > 10 && fit <= 23, `${fit}`);
  assert.equal(keepFirst(-5, fit, 500), 0);
  assert.equal(keepFirst(9999, fit, 500), 500 - fit);
  const first = firstAround(250, fit, 500);
  assert.ok(first <= 250 && 250 < first + fit);
  for (const to of [0, 100, 250, 499]) { const f = firstShowing(first, to, fit, 500); assert.ok(f <= to && to < f + fit, `${to}`); }
});

test('the wave: the dot under the pointer is the biggest, its neighbours swell; without motion only that dot', () => {
  const size = (index, wave) => dotScale({ index, hot: 10, at: 10, current: false, pinned: false, wave, first: 0, fit: 20, total: 20 });
  assert.ok(size(10, true) > size(11, true) && size(11, true) > size(12, true) && size(12, true) > size(17, true));
  assert.ok(size(10, false) > 1);
  assert.equal(size(11, false), 1);
});

test('the question of the reader is found with a few looks, not by asking every message', () => {
  let looks = 0;
  const topOf = (k) => { looks += 1; return k * 100; };
  assert.equal(questionAt(500, topOf, 12345), 123);
  assert.ok(looks <= 12, `${looks}`);
  assert.equal(questionAt(500, topOf, -50), 0);
});

test('keys move along the dots and stop at both ends', () => {
  assert.equal(dotForKey('ArrowDown', 4, 5), 4);
  assert.equal(dotForKey('ArrowUp', 4, 5), 3);
  assert.equal(dotForKey('Home', 4, 5), 0);
  assert.equal(dotForKey('End', 0, 5), 4);
  assert.equal(dotForKey('a', 0, 5), null);
});

test('the search finds words in the question and deep in the answer', () => {
  const messages = chat(4);
  messages[3].content = `${'Long text. '.repeat(400)}The notice period is three months.`;
  const items = questionsOf(messages, HEADINGS, []);
  assert.deepEqual(findQuestions(items, messages, 'NOTICE months').map((i) => i.index), [2]);
  assert.equal(findQuestions(items, messages, '  '), items);
  assert.deepEqual(findQuestions(items, messages, 'nothing like this'), []);
  const line = foundLine(messages[3], 'notice');
  assert.equal(line.find((p) => p.hit).text, 'notice');
  assert.ok(line.map((p) => p.text).join('').indexOf('notice') < 45);
});

test('Arabic and Persian: the other form of a letter and a word without its joiner are found, and marked at their place', () => {
  const word = '\u06a9\u062a\u0627\u0628\u200c\u0647\u0627\u06cc';       // Persian letters, zero-width non-joiner
  const typed = '\u0643\u062a\u0627\u0628 \u0647\u0627\u064a';           // Arabic letters, space
  assert.equal(searchForm(word), searchForm(typed));
  const messages = [{ id: 1, role: 'user', content: `a ${word} b` }];
  assert.equal(findQuestions(questionsOf(messages, HEADINGS, []), messages, typed).length, 1);
  assert.deepEqual(foundLine(messages[0], typed).filter((p) => p.hit).map((p) => p.text), [word.slice(0, 4), word.slice(5)]);
});

test('the dots use the one scroll helper of the chat and stand beside the text, not over it', () => {
  const area = read('components/ChatArea.jsx');
  assert.match(area, /<ChatDots [^>]*box=\{follow\.box\} goTo=\{follow\.goTo\}/);
  assert.doesNotMatch(read('components/ChatDots.jsx'), /scrollIntoView|scrollTo\(|scrollTop =/);
  // from the width where the app has its own bar, the column of the chat buttons stays free of text
  assert.match(read('components/ChatArea.module.css'), /min-width: 621px\) and \(max-width: 1320px\)/);
});

test('Japanese and Chinese have no spaces: the line begins near the word, and a short text keeps its words', () => {
  const long = '\u3053\u308c\u306f\u9577\u3044\u6587\u7ae0\u3067\u3059\u3002'.repeat(60);
  const word = '\u671f\u9650';                                             // "deadline"
  const msg = { role: 'user', content: `${long}${word}${long}` };
  const line = foundLine(msg, word);
  assert.equal(line.find((p) => p.hit)?.text, word);
  assert.ok(line.map((p) => p.text).join('').indexOf(word) < 45);
  assert.ok(previewText({ role: 'user', content: `ABC ${long}` }, 100).length > 90, 'not only "ABC"');
  assert.ok(!/[\ud800-\udbff](?![\udc00-\udfff])/.test(previewText({ role: 'user', content: `a${'\u{1F600}'.repeat(200)}` }, 100)));
});

test('Turkish: a capital i with a dot is one letter, the word is marked at its place', () => {
  const msg = { role: 'user', content: '\u0130stanbul ve \u0130zmir' };
  assert.deepEqual(foundLine(msg, 'izmir').filter((p) => p.hit).map((p) => p.text), ['\u0130zmir']);
  assert.equal(searchForm('\u0130').length, 1);
});

test('the list opens with the question the reader is at in sight, also once the rows have their real height', () => {
  const list = read('components/QuestionList.jsx');
  assert.match(list, /scrollTop = row\.offsetTop - rows\.current\.firstElementChild\.offsetHeight/, 'below the day, which stays on top');
  assert.match(list, /requestAnimationFrame\(\(\) => show\(more - 1\)\)/, 'rows out of sight only have a guessed height (content-visibility)');
});
