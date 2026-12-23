// A web task in Portuguese writes its notes under the answer in Portuguese (film test 21 Dec 2026: the Portuguese
// build showed English notes, because the task language had no code of the app's texts).
const test = require('node:test');
const assert = require('node:assert/strict');
const { LANGUAGE_CODES, notDoneText } = require('../webtask-texts');

test('Portuguese tasks get the Portuguese texts of the app', () => {
  assert.equal(LANGUAGE_CODES.Portuguese, 'pt');
  const en = notDoneText('English', 'notsent');
  const pt = notDoneText('Portuguese', 'notsent');
  assert.notEqual(pt, en);
  assert.match(pt, /StarkLLM/);
});
