// A web task in Russian writes its notes under the answer in Russian: the task language has a code of the app's texts
// (as for Portuguese, test/webtask-texts-pt.test.js).
const test = require('node:test');
const assert = require('node:assert/strict');
const { LANGUAGE_CODES, notDoneText } = require('../webtask-texts');

test('Russian tasks get the Russian texts of the app', () => {
  assert.equal(LANGUAGE_CODES.Russian, 'ru');
  const en = notDoneText('English', 'notsent');
  const ru = notDoneText('Russian', 'notsent');
  assert.notEqual(ru, en);
  assert.match(ru, /StarkLLM/);
});
