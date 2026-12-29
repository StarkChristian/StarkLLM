// A web task in Indonesian writes its notes under the answer in Indonesian: the task language has a code of the
// app's texts (as for Portuguese and Hindi, test/webtask-texts-pt.test.js).
const test = require('node:test');
const assert = require('node:assert/strict');
const { LANGUAGE_CODES, notDoneText } = require('../webtask-texts');

test('Indonesian tasks get the Indonesian texts of the app', () => {
  assert.equal(LANGUAGE_CODES.Indonesian, 'id');
  const en = notDoneText('English', 'notsent');
  const id = notDoneText('Indonesian', 'notsent');
  assert.notEqual(id, en);
  assert.match(id, /StarkLLM/);
  assert.match(id, /TIDAK dikirim/);
});
