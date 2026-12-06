// The document bank (step one): what the page works out itself, and the promises that can be read from the source:
// the bank session stays in memory, an export is asked for with the user's yes, and the bank locks when it is left.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { BANK_ACCEPT, isBankFile, viewerFor, defaultLockMode, kindIndex, groupDocuments, matchesSearch, expiryBadge, fieldProblem,
  startFields, solarParts, solarValue, dateParts } from '../src/utils/docbank.js';

const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');

const PACKS = [
  { pack: 'common', country: null, calendar: 'gregorian', enabled: true, kinds: [{ id: 'common.contract', name: 'Contract', fields: [] }] },
  { pack: 'de', country: 'DE', calendar: 'gregorian', enabled: true, kinds: [
    { id: 'de.tax_id', name: 'Tax identification number', fields: [{ id: 'number', type: 'number', pattern: '^[0-9]{11}$', required: true, copy: true }] },
    { id: 'de.passport', name: 'Passport', fields: [{ id: 'number', type: 'text', pattern: '^[A-Z0-9]{9}$' }, { id: 'expires', type: 'date' }] }] },
];
const DOCS = [
  { id: 3, kind: 'de.passport', title: 'Erika', fields: { number: 'C01X00T47', expires: '2031-03-14' }, files: [{ id: 1, name: 'pass-scan.pdf' }], state: 'valid', days_left: 1563 },
  { id: 2, kind: 'de.tax_id', title: '', fields: { number: '12345678901' }, files: [{ id: 2, name: 'bzst.pdf' }], state: null, days_left: null },
  { id: 1, kind: 'common.contract', title: 'Strom', fields: {}, files: [], state: 'soon', days_left: 12 },
];

test('which files the bank takes and how it shows them', () => {
  for (const name of ['a.pdf', 'Scan.PDF', 'photo.JPG', 'x.jpeg', 'x.png', 'x.webp', 'fax.tiff', 'fax.tif']) assert.ok(isBankFile(name), name);
  for (const name of ['a.docx', 'a.exe', 'pdf', '', null, 'a.pdf.exe', 'notes.txt']) assert.ok(!isBankFile(name), String(name));
  assert.equal(BANK_ACCEPT, '.pdf,.png,.jpg,.jpeg,.webp,.tif,.tiff');
  assert.equal(viewerFor('application/pdf'), 'pdf');
  assert.equal(viewerFor('image/jpeg'), 'picture');
  assert.equal(viewerFor('image/tiff'), 'none');
});

test('the lock a new bank starts with', () => {
  assert.equal(defaultLockMode({ available: true }), 'device');      // the PC can confirm: each time the bank is opened
  assert.equal(defaultLockMode({ available: false }), 'app');        // else the protection of the app
  assert.equal(defaultLockMode(null), 'app');                        // a browser without the desktop app
});

test('documents by country and kind, in the order of the catalogue', () => {
  const groups = groupDocuments(DOCS, PACKS);
  assert.deepEqual(groups.map((g) => [g.pack, g.kinds.map((k) => [k.kind.id, k.docs.map((d) => d.id)])]),
    [['common', [['common.contract', [1]]]], ['de', [['de.tax_id', [2]], ['de.passport', [3]]]]]);
  assert.deepEqual(groupDocuments([], PACKS), []);
  assert.equal(kindIndex(PACKS)['de.passport'].country, 'DE');
  assert.equal(kindIndex(PACKS)['common.contract'].pack, 'common');
});

test('search finds titles, kinds, numbers and file names', () => {
  const name = (d) => kindIndex(PACKS)[d.kind].name;
  const found = (q) => DOCS.filter((d) => matchesSearch(d, name(d), q)).map((d) => d.id);
  assert.deepEqual(found(''), [3, 2, 1]);
  assert.deepEqual(found('erika'), [3]);
  assert.deepEqual(found('PASSPORT'), [3]);
  assert.deepEqual(found('12 345 678 901'), [2]);                   // spaces in a number do not matter
  assert.deepEqual(found('123.456'), [2]);
  assert.deepEqual(found('bzst'), [2]);
  assert.deepEqual(found('nothing like this'), []);
});

test('the badge of a card', () => {
  assert.deepEqual(expiryBadge(DOCS[0]), { tone: 'ok', days: 1563 });
  assert.deepEqual(expiryBadge(DOCS[2]), { tone: 'soon', days: 12 });
  assert.deepEqual(expiryBadge({ state: 'expired', days_left: -3 }), { tone: 'expired', days: -3 });
  assert.equal(expiryBadge(DOCS[1]), null);                         // a tax number does not end
});

test('a field is checked before it is sent', () => {
  const tax = PACKS[1].kinds[0].fields[0];
  assert.equal(fieldProblem(tax, ''), 'required');
  assert.equal(fieldProblem(tax, '12345678901'), null);
  assert.equal(fieldProblem(tax, '12 345 678 901'), null);
  assert.equal(fieldProblem(tax, '1234567890'), 'pattern');
  const pass = PACKS[1].kinds[1].fields[0];
  assert.equal(fieldProblem(pass, ''), null);                       // not required
  assert.equal(fieldProblem(pass, 'c01x00t47'), null);
  assert.equal(fieldProblem(pass, 'C01'), 'pattern');
  assert.equal(fieldProblem({ id: 'expires', type: 'date' }, 'anything'), null);     // the engine reads the date
  assert.deepEqual(startFields(PACKS[1].kinds[1], { number: 'C01X00T47', unknown: 'x' }), { number: 'C01X00T47', expires: '' });
  assert.deepEqual(startFields(undefined, { a: 1 }), {});
});

test('Solar Hijri days for the Persian interface', () => {
  assert.deepEqual(solarParts('2026-12-02'), { y: 1405, m: 9, d: 11 });
  assert.deepEqual(solarParts('2031-04-09'), { y: 1410, m: 1, d: 20 });
  assert.equal(solarParts('not a day'), null);
  assert.equal(solarValue(1405, 9, 11), 'sh:1405-9-11');
  assert.equal(solarValue('\u06f1\u06f4\u06f0\u06f5', '\u06f9', '\u06f1\u06f1'), 'sh:1405-9-11');       // typed with Persian digits
  assert.equal(solarValue(1405, 13, 1), '');
  assert.equal(solarValue('', '', ''), '');
  assert.equal(solarValue(2026, 12, 2), '');                        // a Gregorian year is no Solar Hijri year
  assert.deepEqual(dateParts('sh:1405-9-11'), { y: 1405, m: 9, d: 11 });
  assert.deepEqual(dateParts('2026-12-02'), { y: 1405, m: 9, d: 11 });
});

test('the bank session lives in memory only, and the page locks when it is left', () => {
  const api = read('../src/utils/docbankApi.js');
  assert.doesNotMatch(api, /localStorage|sessionStorage|indexedDB|document\.cookie/);
  assert.match(api, /headers\['X-Docbank-Session'\] = session/);
  const page = read('../src/components/DocumentBank.jsx');
  assert.doesNotMatch(page, /localStorage|sessionStorage/);
  assert.match(page, /useEffect\(\(\) => \(\) => \{ lockBank\(tokenRef\.current\); \}, \[\]\)/);     // leaving the page
  assert.match(page, /setTimeout\(lock, idleMinutes \* 60 \* 1000\)/);                               // minutes without use
  assert.match(page, /URL\.revokeObjectURL/);                                                        // a shown file is dropped
});

test('an export is one file, asked for, with the warning', () => {
  const page = read('../src/components/DocumentBank.jsx');
  const exports = [...page.matchAll(/\/export`/g)];
  assert.equal(exports.length, 1);
  const fn = page.slice(page.indexOf('const exportNow'), page.indexOf('const deleteNow'));
  assert.match(fn, /acknowledged: true/);
  // the only caller of exportNow is the confirm button of the warning
  assert.deepEqual([...page.matchAll(/exportNow\(/g)].length, 1);
  assert.match(page, /ask\.type === 'export'[\s\S]{0,700}onConfirm=\{\(\) => exportNow\(ask\)\}/);
  assert.match(page, /not encrypted and not locked any more/);
});

test('only the bank page, its settings and the question after an upload talk to the bank', () => {
  const src = new URL('../src/', import.meta.url);
  const all = (dir) => readdirSync(new URL(dir, src), { withFileTypes: true })
    .flatMap((e) => (e.isDirectory() ? all(`${dir}${e.name}/`) : [`${dir}${e.name}`]));
  const knowing = all('').filter((f) => /\.(jsx?|mjs)$/.test(f) && /docbank/i.test(readFileSync(new URL(f, src), 'utf8'))).sort();
  assert.deepEqual(knowing, ['App.jsx', 'components/DocbankOffer.jsx', 'components/DocbankSettings.jsx', 'components/DocumentBank.jsx',
    'components/Settings.jsx', 'utils/docbank.js', 'utils/docbankApi.js']);
  // the chat sends nothing of the bank: the app only asks "which kind is this upload?" and reads how many documents end soon
  const app = read('../src/App.jsx');
  const calls = [...app.matchAll(/\/api\/v1\/docbank\/([a-z-]+)/g)].map((m) => m[1]).sort();
  assert.deepEqual(calls, ['settings', 'status', 'suggest']);
});

test('the question after an upload stores nothing by itself', () => {
  const offer = read('../src/components/DocbankOffer.jsx');
  assert.doesNotMatch(offer, /fetch\(|bankCall/);
  for (const handler of ['onYes', 'onNo', 'onOtherKind', 'onNever']) assert.match(offer, new RegExp(`onClick=\\{${handler}\\}`));
  const app = read('../src/App.jsx');
  assert.match(app, /if \(hit && hit\.kind\) setBankOffer/);          // no kind named: no question
});
