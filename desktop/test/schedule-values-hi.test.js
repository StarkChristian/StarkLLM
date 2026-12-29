// The change alert of a scheduled web task (schedule-values.js) with answers from India: rupees in their signs and
// names (₹, Rs., INR, schedule-words/hi.json), the Indian grouping of large numbers (1,00,000), Devanagari digits and
// the status words of Hindi pages. Without them a new price next to a date or a status word was not noticed.
const test = require('node:test');
const assert = require('node:assert/strict');
const s = require('../schedule-core');
const { valuesOf, asciiDigits, numberOf } = require('../schedule-values');

const keys = (answer) => valuesOf(answer).values.map((v) => v.key);

test('rupees are one currency however they are written', () => {
  assert.deepEqual(keys('कीमत ₹499 है।'), ['money:INR:499']);
  for (const other of ['अब भी 499 रुपये।', 'Rs. 499', 'Rs 499', 'INR 499.00', '499 रुपए', 'रु. 499', '499 rupees']) assert.equal(s.changed('कीमत ₹499 है।', other), false, other);
  assert.deepEqual(s.changeOf('किराया ₹499', 'किराया अब ₹599'), { before: ['₹499'], after: ['₹599'] });
  // a date in the answer: the new price is still noticed
  assert.equal(s.changed('12/01/2027 को किराया ₹499', '12/01/2027 को किराया ₹599'), true);
  assert.deepEqual(keys('50 डॉलर या 45 यूरो'), ['money:USD:50', 'money:EUR:45']);
});

test('the Indian grouping of large numbers is one number', () => {
  assert.equal(numberOf('1,00,000'), '100000');
  assert.equal(numberOf('12,34,567.50'), '1234567.5');
  assert.deepEqual(keys('₹1,00,000'), ['money:INR:100000']);
  assert.equal(s.changed('Rs. 1,20,000', 'INR 120000'), false);
  assert.deepEqual(s.changeOf('फ़ोन ₹1,00,000 का है', 'फ़ोन ₹1,00,500 का है'), { before: ['₹1,00,000'], after: ['₹1,00,500'] });
  assert.deepEqual(valuesOf('कुल 2,50,000 लोग').numbers.map((n) => n.key), ['number:250000']);
  // the grouping of the other languages reads as before
  assert.deepEqual(keys('1,234,567 EUR and 1.234,56 €'), ['money:EUR:1234567', 'money:EUR:1234.56']);
  assert.deepEqual(valuesOf('sizes 5, 10 and 150').numbers.map((n) => n.key), ['number:5', 'number:10', 'number:150']);
});

test('Devanagari digits read like ASCII', () => {
  assert.equal(asciiDigits('₹४९९ और १२:३०'), '₹499 और 12:30');
  assert.equal(s.changed('कीमत ₹४९९', 'कीमत ₹499'), false);
});

test('the status words of Hindi pages are values', () => {
  assert.equal(s.changed('किताब उपलब्ध है', 'किताब उपलब्ध नहीं है'), true);
  assert.equal(s.changed('किताब उपलब्ध है', 'The book is available.'), false);
  assert.deepEqual(s.changeOf('फ़ोन स्टॉक में है', 'फ़ोन स्टॉक में नहीं है'), { before: ['स्टॉक में'], after: ['स्टॉक में नहीं'] });
  assert.equal(s.changed('ट्रेन समय पर है', 'ट्रेन की स्थिति: समय पर'), false);
  assert.deepEqual(keys('उड़ान रद्द कर दी गई है'), ['status:cancelled']);
  assert.deepEqual(keys('ट्रेन 20 मिनट देरी से चल रही है'), ['status:delayed']);
  assert.deepEqual(keys('यह अनुपलब्ध है और दुकान बंद है'), ['status:unavailable', 'status:closed']);
});

test('lakh groups are read only in an answer in Hindi script or with rupees; any other answer reads as before', () => {
  const all = (answer) => { const v = valuesOf(answer); return [...v.values, ...v.numbers].map((x) => x.key); };
  // as in the released program: a comma before two digits is a decimal comma, the rest is not read
  assert.deepEqual(all('1,20,300 EUR'), ['number:1.2']);
  assert.deepEqual(all('sizes 1,20,300'), ['number:1.2']);
  assert.deepEqual(all('Preis 1.234,56 € statt 1,20,300'), ['money:EUR:1234.56', 'number:1.2']);
  assert.deepEqual(all('Total 12,34,567.50 USD'), ['number:12.34']);
  assert.deepEqual(all('USD 1,25,000'), ['money:USD:1.25']);
  assert.deepEqual(all('1,00,000 people came'), ['number:1']);
  assert.deepEqual(all('リスト 1,20,300 円'), ['number:1.2']);
  assert.deepEqual(all('1,20,300 toman'), ['number:1.2']);
  assert.deepEqual(all("CHF 1'234.50, 12,5 % und 1 234,56 €"), ['percent:12.5', 'money:CHF:1234.5', 'money:EUR:1234.56']);
  assert.deepEqual(all('1,234 EUR and 71,50 EUR'), ['money:EUR:1234', 'money:EUR:71.5']);
  // rupees or Hindi script: one number
  assert.deepEqual(all('1,20,300 Rs'), ['money:INR:120300']);
  assert.deepEqual(all('₹1,20,300'), ['money:INR:120300']);
  assert.deepEqual(all('1,20,300 रुपये'), ['money:INR:120300']);
  assert.deepEqual(all('The price is 1,20,300 rupees'), ['money:INR:120300']);
});
