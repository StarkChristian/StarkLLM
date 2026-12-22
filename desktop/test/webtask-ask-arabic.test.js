// The same question in other words, in Arabic and Persian (MSI beta.3 and 18 Dec 2026, ar W14: the insurance number was
// asked for twice after "I don't have it"). Words as \u escapes (docs/RULES.md R2); the sentences are our own wording, not
// the model's, which the log of that round did not keep.
const test = require('node:test');
const assert = require('node:assert');
const { sameQuestion, lacks, declines } = require('../webtask-checks');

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

// The cause MSI found the same evening: "I don't have it with me now" was not read as a no, so the question was allowed again.
test('"I do not have it with me now" is a no, "I have no objection" is not', () => {
  for (const a of ['\u0644\u064a\u0633 \u0645\u0639\u064a \u0627\u0644\u0622\u0646.', '\u0644\u064a\u0633 \u0639\u0646\u062f\u064a \u0627\u0644\u0622\u0646.', '\u0644\u064a\u0633 \u0644\u062f\u064a \u0645\u0639\u0644\u0648\u0645\u0627\u062a \u0623\u062e\u0631\u0649.', '\u0644\u0627 \u0623\u0639\u0631\u0641\u0647 \u0627\u0644\u0622\u0646.', '\u0644\u0627 \u0623\u062a\u0630\u0643\u0631\u0647.', '\u0644\u0627 \u064a\u0648\u062c\u062f \u0644\u062f\u064a.', '\u0627\u0644\u0627\u0646 \u0647\u0645\u0631\u0627\u0647\u0645 \u0646\u06cc\u0633\u062a.', '\u0646\u062f\u0627\u0631\u0645.', '\u06cc\u0627\u062f\u0645 \u0646\u06cc\u0633\u062a.']) { assert.strictEqual(lacks(a), true, a); assert.strictEqual(declines(a), true, a); }
  for (const a of ['\u0644\u064a\u0633 \u0644\u062f\u064a \u0645\u0627\u0646\u0639.', '\u0644\u064a\u0633 \u0639\u0646\u062f\u064a \u0623\u064a \u0627\u0639\u062a\u0631\u0627\u0636.', '\u0645\u0634\u06a9\u0644\u06cc \u0646\u062f\u0627\u0631\u0645.', '\u0627\u0644\u0631\u0642\u0645 \u0645\u0639\u064a: A123456789', '\u0646\u0639\u0645\u060c \u064a\u0648\u0645 \u0627\u0644\u062b\u0644\u0627\u062b\u0627\u0621.']) { assert.strictEqual(lacks(a), false, a); assert.strictEqual(declines(a), false, a); }
});
test('the two questions of that run are the same question', () => {
  assert.strictEqual(sameQuestion('\u064a\u0631\u062c\u0649 \u0625\u062f\u062e\u0627\u0644 \u0631\u0642\u0645 \u0627\u0644\u062a\u0623\u0645\u064a\u0646 (Versichertennummer) \u0627\u0644\u062e\u0627\u0635 \u0628\u0643 \u0644\u0625\u0643\u0645\u0627\u0644 \u0627\u0644\u062d\u062c\u0632.', '\u064a\u0631\u062c\u0649 \u0627\u0644\u0622\u0646 \u0625\u062f\u062e\u0627\u0644 \u0631\u0642\u0645 \u0627\u0644\u062a\u0623\u0645\u064a\u0646 (Versichertennummer) \u0627\u0644\u062e\u0627\u0635 \u0628\u0643 \u0641\u064a \u0627\u0644\u062d\u0642\u0644 \u0627\u0644\u0645\u062e\u0635\u0635\u060c \u0641\u0647\u0648 \u0645\u0637\u0644\u0648\u0628 \u0644\u0625\u062a\u0645\u0627\u0645 \u0627\u0644\u062d\u062c\u0632.'), true);
});
