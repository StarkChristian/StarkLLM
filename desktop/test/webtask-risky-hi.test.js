// Web tasks on a Hindi page: the words on a button that mean "this cannot simply be undone" (webtask-risky/hi.json),
// so the user decides before StarkLLM clicks it. The words are read by webtask-sitewords.js, like fa.json and ar.json.
const test = require('node:test');
const assert = require('node:assert/strict');
const { isRisky } = require('../webtask-core');
const words = require('../webtask-risky/hi.json');

test('buying, paying, booking, sending, deleting and signing up in Hindi ask the user', () => {
  assert.ok(words.length >= 40);
  assert.equal(new Set(words).size, words.length, 'a word stands twice');
  for (const label of words) assert.ok(isRisky(label), label);
  // inside a longer label, with a price, and in the spelling without the nukta or with the other nasal sign
  for (const label of ['अभी खरीदें', '₹499 में खरीदें', 'टिकट बुक करें', 'पैसे भेजें', 'ऑर्डर की पुष्टि करें', 'नया खाता बनाएं', 'UPI से भुगतान करें']) assert.ok(isRisky(label), label);
});

test('looking, searching and moving on a Hindi page do not ask', () => {
  for (const label of ['खोजें', 'और देखें', 'आगे', 'वापस', 'मेन्यू', 'खरीदारी के नियम', 'कीमत देखें', 'उपलब्ध', 'होम', 'भाषा बदलें', 'संपर्क']) assert.ok(!isRisky(label), label);
});
