// A web task in Hindi writes its notes under the answer in Hindi: the task language has a code of the app's texts
// (as for Russian, test/webtask-texts-ru.test.js). A task in Devanagari is taken as Hindi (task-language.js).
const test = require('node:test');
const assert = require('node:assert/strict');
const { LANGUAGE_CODES, notDoneText } = require('../webtask-texts');
const { taskLanguage } = require('../task-language');

test('Hindi tasks get the Hindi texts of the app', () => {
  assert.equal(LANGUAGE_CODES.Hindi, 'hi');
  assert.equal(LANGUAGE_CODES[taskLanguage('\u0926\u093f\u0932\u094d\u0932\u0940 \u0938\u0947 \u092e\u0941\u0902\u092c\u0908 \u0915\u0940 \u0938\u092c\u0938\u0947 \u0938\u0938\u094d\u0924\u0940 \u091f\u094d\u0930\u0947\u0928 \u0916\u094b\u091c\u0947\u0902')], 'hi');
  const en = notDoneText('English', 'notsent');
  const hi = notDoneText('Hindi', 'notsent');
  assert.notEqual(hi, en);
  assert.match(hi, /StarkLLM/);
  assert.match(hi, /[\u0900-\u097f]/);
});
