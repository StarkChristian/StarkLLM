// §54: left-to-right islands (file names, web addresses, paths, e-mail addresses, Latin dates, versions, amounts with a
// currency code) in an Arabic or Persian answer are isolated, so the browser does not reorder them. Arabic and Persian
// are written as \u escapes: only the translation files hold Arabic script (scripts/check-languages.py).
import test from 'node:test';
import assert from 'node:assert/strict';
import MarkdownIt from 'markdown-it';
import { ltrRuns, isolateLtrRuns, paragraphDirections } from '../src/utils/bidi.js';

// Arabic
const MASDAR = '\u0627\u0644\u0645\u0635\u062f\u0631'; // the source
const RABIT = '\u0627\u0644\u0631\u0627\u0628\u0637'; // the link
const WA = '\u0648'; // and
const ARTICLE = '\u0643\u0627\u062a\u062f\u0631\u0627\u0626\u064a\u0629_\u0622\u062e\u0646'; // Aachen Cathedral
const BADA = '\u0628\u062f\u0623 \u0627\u0644\u0628\u0646\u0627\u0621 \u0641\u064a \u0627\u0644\u0639\u0627\u0645'; // building began in the year
const RASALA = '\u0623\u0631\u0633\u0644 \u0631\u0633\u0627\u0644\u0629 \u0625\u0644\u0649'; // send a letter to
// Persian
const TA = '\u062a\u0627';
const TARIKH = '\u062a\u0627\u0631\u06cc\u062e'; // date
const BEPARDAZID = '\u0628\u067e\u0631\u062f\u0627\u0632\u06cc\u062f'; // pay
const MABLAGH = '\u0645\u0628\u0644\u063a'; // amount
const PUSHE = '\u067e\u0648\u0634\u0647\u0654'; // the folder of
const NOSKHE = '\u0646\u0633\u062e\u0647\u0654'; // version
const FILE = '\u0641\u0627\u06cc\u0644';
const RA = '\u0631\u0627';
const BAZ = '\u0628\u0627\u0632 \u06a9\u0646\u06cc\u062f'; // open

function chatMd(ui = 'rtl') {
  const md = new MarkdownIt({ html: false, linkify: true });
  md.linkify.set({ fuzzyLink: false, fuzzyEmail: false });
  paragraphDirections(md, ui);
  isolateLtrRuns(md, ui);
  return md;
}
const bdi = (s) => `<bdi dir="ltr">${s}</bdi>`;
const runsOf = (s) => ltrRuns(s).map(({ start, end }) => s.slice(start, end));

test('ltrRuns finds file names, addresses, paths, dates, versions and amounts, without the sentence punctuation', () => {
  assert.deepEqual(runsOf(`${MASDAR}: 07-smilewell-dental-invoice.pdf.`), ['07-smilewell-dental-invoice.pdf']);
  assert.deepEqual(runsOf('(05-national-tax-office-statement.pdf)'), ['05-national-tax-office-statement.pdf']);
  assert.deepEqual(runsOf(`${RABIT}: https://ar.wikipedia.org/wiki/${ARTICLE}\u060c ${WA}`), [`https://ar.wikipedia.org/wiki/${ARTICLE}`]);
  assert.deepEqual(runsOf('see https://en.wikipedia.org/wiki/Aachen_(city).'), ['https://en.wikipedia.org/wiki/Aachen_(city)']);
  assert.deepEqual(runsOf('(https://x.org/a)'), ['https://x.org/a']);
  assert.deepEqual(runsOf(`${TA} 12 December 2026 ${BEPARDAZID}`), ['12 December 2026']);
  assert.deepEqual(runsOf('December 4, 2026 / Dec 2026'), ['December 4, 2026', 'Dec 2026']);
  assert.deepEqual(runsOf(`${MABLAGH} GBP 63.40 ${WA} 84,20 EUR`), ['GBP 63.40', '84,20 EUR']);
  assert.deepEqual(runsOf(`${RASALA} info@stadtwerke-beispiel.de.`), ['info@stadtwerke-beispiel.de']);
  assert.deepEqual(runsOf(`${PUSHE} C:\\StarkLLM-test\\watch ${RA}`), ['C:\\StarkLLM-test\\watch']);
  assert.deepEqual(runsOf(`${PUSHE} ~/Documents/tax/2026 ${WA} /usr/local/bin`), ['~/Documents/tax/2026', '/usr/local/bin']);
  assert.deepEqual(runsOf(`${TARIKH} 2026-12-04 ${WA} 2026-12-04T09:30`), ['2026-12-04', '2026-12-04T09:30']);
  assert.deepEqual(runsOf(`${NOSKHE} v2.7.0-rc6 ${WA} 5.6.0`), ['v2.7.0-rc6', '5.6.0']);
});

test('ltrRuns leaves plain numbers, words and decimals alone', () => {
  assert.deepEqual(runsOf(`${BADA} 792.`), []);
  assert.deepEqual(runsOf('StarkLLM Ollama 17.2 63.40 1/2 km/h'), []);
  assert.deepEqual(runsOf('May I ask?'), []);
});

test('in an Arabic answer, file names in the source line are isolated', () => {
  const html = chatMd().render(`${MASDAR}: 07-smilewell-dental-invoice.pdf ${WA} (05-national-tax-office-statement.pdf).`);
  assert.ok(html.includes(bdi('07-smilewell-dental-invoice.pdf')), html);
  assert.ok(html.includes(`(${bdi('05-national-tax-office-statement.pdf')}).`), html);
});

test('a linked web address keeps its link and is isolated left to right', () => {
  const html = chatMd().render(`${RABIT}: https://ar.wikipedia.org/wiki/${ARTICLE}`);
  assert.match(html, /<a href="https:\/\/ar\.wikipedia\.org\/wiki\/%D9%83[^"]*" dir="ltr">https:\/\/ar\.wikipedia\.org\/wiki\//);
  const named = chatMd().render(`${RABIT}: [Wikipedia](https://ar.wikipedia.org/wiki/Aachen)`);
  assert.ok(named.includes('<a href="https://ar.wikipedia.org/wiki/Aachen" dir="ltr">Wikipedia</a>'), named);
  // a link with Arabic text stays as it is
  const arabic = chatMd().render(`${RABIT}: [${ARTICLE}](https://ar.wikipedia.org/wiki/Aachen)`);
  assert.ok(arabic.includes(`<a href="https://ar.wikipedia.org/wiki/Aachen">${ARTICLE}</a>`), arabic);
});

test('Persian dates, amounts, versions, paths and inline code are isolated', () => {
  const html = chatMd().render(`${FILE} \`total.ps1\` ${RA} ${TA} 12 December 2026 ${BEPARDAZID}: GBP 63.40 (${NOSKHE} 2.7.0) ${PUSHE} C:\\StarkLLM-test\\watch ${BAZ}.`);
  assert.ok(html.includes('<code dir="ltr">total.ps1</code>'), html);
  assert.ok(html.includes(bdi('12 December 2026')), html);
  assert.ok(html.includes(bdi('GBP 63.40')), html);
  assert.ok(html.includes(`(${NOSKHE} ${bdi('2.7.0')})`), html);
  assert.ok(html.includes(bdi('C:\\StarkLLM-test\\watch')), html);
});

test('lists, headings and table cells of a right-to-left answer are covered too', () => {
  const html = chatMd().render(`## ${MASDAR} report.pdf\n\n- ${FILE} a.pdf\n- ${FILE} b.docx\n\n| ${FILE} | ${TARIKH} |\n|---|---|\n| c.xlsx | 2026-12-04 |\n`);
  for (const run of ['report.pdf', 'a.pdf', 'b.docx']) assert.ok(html.includes(bdi(run)), `${run}: ${html}`);
});

test('left-to-right paragraphs, code blocks and the English UI are not touched', () => {
  const en = 'Source: 07-smilewell-dental-invoice.pdf, see https://example.org on 12 December 2026.';
  assert.ok(!chatMd().render(en).includes('<bdi'));
  assert.ok(!chatMd('ltr').render(en).includes('<bdi'));
  const block = chatMd().render(`${MASDAR}:\n\n\`\`\`\nGet-Content C:\\data\\total.ps1\n\`\`\`\n`);
  assert.ok(!block.includes('<bdi'), block);
  assert.ok(block.includes('<pre><code>Get-Content C:\\data\\total.ps1'), block);
  // an English paragraph in an Arabic answer stays as it was
  const mixed = chatMd().render(`${MASDAR}: a.pdf\n\nThe file b.pdf is attached.`);
  assert.ok(mixed.includes(bdi('a.pdf')) && !mixed.includes(bdi('b.pdf')), mixed);
});

test('a file name inside bold text is isolated, a file name inside a link is not split', () => {
  const html = chatMd().render(`${MASDAR}: **07-a.pdf** [08-b.pdf](https://x.org/08-b.pdf)`);
  assert.ok(html.includes(`<strong>${bdi('07-a.pdf')}</strong>`), html);
  assert.ok(html.includes('<a href="https://x.org/08-b.pdf" dir="ltr">08-b.pdf</a>'), html);
});
