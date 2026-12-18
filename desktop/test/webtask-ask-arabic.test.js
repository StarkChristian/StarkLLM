// The same question in other words, in Arabic and Persian (MSI beta.3 and 18 Dec 2026, ar W14: the insurance number was
// asked for twice after "I don't have it"). Words as \u escapes (docs/RULES.md R2); the sentences are our own wording, not
// the model's, which the log of that round did not keep.
const test = require('node:test');
const assert = require('node:assert');
const { sameQuestion } = require('../webtask-checks');

const AR1 = '\u0645\u0627 \u0647\u0648 \u0631\u0642\u0645 \u0627\u0644\u062a\u0623\u0645\u064a\u0646 \u0627\u0644\u0635\u062d\u064a\u061f'; // what is the health insurance number?
const AR2 = '\u064a\u0631\u062c\u0649 \u062a\u0632\u0648\u064a\u062f\u064a \u0628\u0631\u0642\u0645 \u062a\u0623\u0645\u064a\u0646\u0643 \u0627\u0644\u0635\u062d\u064a'; // please give me your health insurance number
const AR3 = '\u0645\u0627 \u0647\u0648 \u0633\u0628\u0628 \u0627\u0644\u0632\u064a\u0627\u0631\u0629\u061f'; // what is the reason for the visit?
const AR4 = '\u0645\u0627 \u0647\u0648 \u0639\u0646\u0648\u0627\u0646\u0643 \u0627\u0644\u0628\u0631\u064a\u062f\u064a\u061f'; // what is your postal address?
const FA1 = '\u0634\u0645\u0627\u0631\u0647 \u0628\u06cc\u0645\u0647 \u0634\u0645\u0627 \u0686\u06cc\u0633\u062a\u061f'; // what is your insurance number?
const FA2 = '\u0644\u0637\u0641\u0627 \u0634\u0645\u0627\u0631\u0647 \u0628\u06cc\u0645\u0647 \u062e\u0648\u062f \u0631\u0627 \u0628\u06af\u0648\u06cc\u06cc\u062f'; // please say your insurance number

test('the same question with another article or ending is the same question', () => {
  assert.strictEqual(sameQuestion(AR1, AR2), true);
  assert.strictEqual(sameQuestion(FA1, FA2), true);
});
test('another question stays another question', () => {
  for (const q of [AR3, AR4]) { assert.strictEqual(sameQuestion(AR1, q), false); assert.strictEqual(sameQuestion(AR2, q), false); }
  assert.strictEqual(sameQuestion(AR3, AR4), false);
});
