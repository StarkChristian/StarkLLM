import { test } from 'node:test';
import assert from 'node:assert/strict';
import { answerLineRange, passageRange, asciiDigits } from '../src/utils/sourceLine.js';

// the page text of the tour letter Stadtwerke-Rechnung.pdf as the engine reads it (one text line per line)
const LETTER = [
  'Stadtwerke Musterstadt GmbH', 'Am Wasserturm 5', '12345 Musterstadt', '0000 123456-0', 'kundenservice@stadtwerke-',
  'musterstadt.example', 'Stadtwerke Musterstadt GmbH · Am Wasserturm 5 · 12345', 'Musterstadt', 'Frau Anna Becker',
  'Lindenstraße 23', '12345 Musterstadt', 'Datum', '03.11.2026', 'Kundennummer', '4471-2093', 'Rechnungsnummer',
  '2026-118734', 'Ihre Stromrechnung', 'Sehr geehrte Frau Becker,',
  'für Ihre Stromlieferung in der Lindenstraße 23 im Zeitraum 01.09.2026 bis 31.10.2026', 'berechnen wir Ihnen:',
  'Arbeitspreis: 412 kWh (Zählerstand 18.204 → 18.616)', '108,81 €', 'Grundpreis: 61 Tage', '19,59 €',
  'Rechnungsbetrag', '128,40 €', 'Im Rechnungsbetrag ist die Umsatzsteuer von 19 % enthalten: 20,50 €.',
  'Bitte überweisen Sie den Rechnungsbetrag von 128,40 € bis zum 15.12.2026 unter Angabe',
  'der Rechnungsnummer.', 'ZAHLUNGSINFORMATIONEN', 'Empfänger', 'Stadtwerke Musterstadt GmbH', 'IBAN',
  'DE00 0000 0000 0000 0000 01', 'Verwendungszweck', 'Rechnung 2026-118734', 'Betrag', '128,40 €', 'Fällig am',
  '15.12.2026', 'Mit freundlichen Grüßen', 'Ihr Kundenservice', 'Stadtwerke Musterstadt GmbH', '',
].join('\n');

const ANSWER = 'Bis Jahresende musst du Folgendes bezahlen:\n\n'
  + '- **Stadtwerke-Rechnung**: 128,40 € bis zum 15.12.2026 [Stadtwerke-Rechnung.pdf]\n'
  + '- **Grundsteuer**: 186,00 € bis zum 15.11.2026 [Grundsteuer.pdf]\n\nInsgesamt: 314,40 €.';

const marked = (text, r) => (r ? text.slice(r[0], r[1]) : null);

test('a letter is opened at the sentence the amount and the due date come from, not at its letterhead', () => {
  const r = answerLineRange(LETTER, ANSWER, [0, 700]);
  assert.equal(marked(LETTER, r),
    'Bitte überweisen Sie den Rechnungsbetrag von 128,40 € bis zum 15.12.2026 unter Angabe\nder Rechnungsnummer.');
});

test('an amount written with a dot instead of a comma still finds its line', () => {
  const r = answerLineRange(LETTER, 'You have to pay 128.40 EUR by 15.12.2026.');
  assert.match(marked(LETTER, r), /^Bitte überweisen/);
});

test('a single shared amount marks the line with that amount', () => {
  const text = 'Musterfirma AG\nHauptstraße 1\nDer Beitrag beträgt 42,17 € im Monat.\nViele Grüße';
  assert.equal(marked(text, answerLineRange(text, 'Der Beitrag: 42,17 €')), 'Der Beitrag beträgt 42,17 € im Monat.');
});

test('the cited chunk is searched before the rest of the page', () => {
  const text = 'Summe 99,90 € (Vorjahr)\n' + 'x\n'.repeat(50) + 'Summe 99,90 € in diesem Jahr';
  const r = answerLineRange(text, 'Die Summe ist 99,90 €.', [text.length - 40, text.length]);
  assert.equal(marked(text, r), 'Summe 99,90 € in diesem Jahr');
});

test('no line is chosen when nothing of the answer is on the page (the viewer then marks the chunk start)', () => {
  assert.equal(answerLineRange(LETTER, 'Dazu habe ich nichts gefunden.'), null);
  assert.equal(answerLineRange(LETTER, ''), null);
  assert.equal(answerLineRange('', ANSWER), null);
  // one or two digits alone ("19 %", "5") do not point at a line
  assert.equal(answerLineRange('Am Wasserturm 5\nMwSt 19 %', 'Seite 5, 19 %'), null);
});

// Persian and Arabic letters write their numbers with their own digits; the answer may use either kind
const PERSIAN = [
  'شرکت آب و فاضلاب نمونه', 'تهران، خیابان نمونه، پلاک ۱۲', 'شماره اشتراک', '۴۴۷۱۲۰۹۳',
  'مبلغ قابل پرداخت: ۱٬۲۵۰٬۰۰۰ ریال', 'مهلت پرداخت: ۱۴۰۵/۰۹/۲۳', 'با احترام',
].join('\n');

test('Persian and Arabic digits become ASCII one for one, so positions stay the same', () => {
  assert.equal(asciiDigits('۱۴۰۵/۰۹/۲۳'), '1405/09/23');
  assert.equal(asciiDigits('١٢٨٫٤٠'), '128.40');
  assert.equal(asciiDigits('۱٬۲۵۰٬۰۰۰'), '1,250,000');
  assert.equal(asciiDigits(PERSIAN).length, PERSIAN.length);
  assert.equal(asciiDigits('128,40 €'), '128,40 €');
});

test('an amount in rial written with Persian digits is found from an answer with ASCII digits', () => {
  const r = answerLineRange(PERSIAN, 'You have to pay 1,250,000 rials.');
  assert.equal(marked(PERSIAN, r), 'مبلغ قابل پرداخت: ۱٬۲۵۰٬۰۰۰ ریال');
});

test('a Solar Hijri date is found, whichever digits the answer uses', () => {
  assert.equal(marked(PERSIAN, answerLineRange(PERSIAN, 'The deadline is 1405/09/23.')), 'مهلت پرداخت: ۱۴۰۵/۰۹/۲۳');
  assert.equal(marked(PERSIAN, answerLineRange(PERSIAN, 'مهلت تا ۱۴۰۵/۰۹/۲۳ است.')), 'مهلت پرداخت: ۱۴۰۵/۰۹/۲۳');
  // the page in ASCII digits, the answer in Persian digits
  const page = 'Stadtwerke\nFällig am 15.12.2026\nGrüße';
  assert.equal(marked(page, answerLineRange(page, 'سررسید ۱۵.۱۲.۲۰۲۶ است.')), 'Fällig am 15.12.2026');
});

test('Arabic digits with the Arabic decimal sign find their line', () => {
  const text = 'شركة الكهرباء\nشارع المثال ٥\nالمبلغ المستحق ١٢٨٫٤٠ دينار\nمع التحية';
  assert.equal(marked(text, answerLineRange(text, 'The amount due is 128.40 dinars.')), 'المبلغ المستحق ١٢٨٫٤٠ دينار');
  assert.equal(marked(text, answerLineRange(text, 'المبلغ ١٢٨٫٤٠')), 'المبلغ المستحق ١٢٨٫٤٠ دينار');
});

test('the cited passage is found when the page and the passage use different digits', () => {
  assert.deepEqual(marked(PERSIAN, passageRange(PERSIAN, 'مهلت پرداخت: 1405/09/23')), 'مهلت پرداخت: ۱۴۰۵/۰۹/۲۳');
  const page = 'Finanzamt\nSteuernummer: 38/123/45678\nDatum';
  assert.equal(marked(page, passageRange(page, 'Steuernummer:  ۳۸/۱۲۳/۴۵۶۷۸')), 'Steuernummer: 38/123/45678');
  // as before: line breaks may differ, a short single word is not enough, a missing passage gives null
  assert.equal(marked(LETTER, passageRange(LETTER, 'bis zum 15.12.2026 unter Angabe der Rechnungsnummer.')), 'bis zum 15.12.2026 unter Angabe\nder Rechnungsnummer.');
  assert.equal(passageRange(LETTER, 'IBAN'), null);
  assert.equal(passageRange(LETTER, 'Dieser Satz steht nicht im Brief'), null);
});
