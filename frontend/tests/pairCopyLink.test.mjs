// Settings > Phone, "Copy link" (2.8.1): the same starkllm://pair link as the QR code, copied only on a click, with the
// QR code's single use and expiry (desktop/phonelink.js), never logged, and the note in every UI language.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { copyPairLink, minutesLeft, isPairLink } from '../src/utils/pairLink.js';

const read = (f) => fs.readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
const desktop = (f) => fs.readFileSync(new URL(`../../desktop/${f}`, import.meta.url), 'utf8');
const LINK = 'starkllm://pair?v=1&n=PC&a=192.168.0.2&p=8443&f=AB&c=code';

test('copies exactly the link it is given, and only a pairing link', async () => {
  const written = [];
  const clipboard = { writeText: async (s) => { written.push(s); } };
  assert.equal(await copyPairLink(clipboard, LINK), true);
  assert.deepEqual(written, [LINK]);
  for (const other of ['', 'https://example.com', 'starkllm://deadlines', null, undefined, 42]) {
    assert.equal(await copyPairLink(clipboard, other), false, String(other));
  }
  assert.deepEqual(written, [LINK]);
  assert.equal(isPairLink(LINK), true);
});

test('a refused clipboard (confidential mode) or none at all is reported, not thrown', async () => {
  assert.equal(await copyPairLink({ writeText: async () => { throw new Error('confidential'); } }, LINK), false);
  assert.equal(await copyPairLink(null, LINK), false);
  assert.equal(await copyPairLink({}, LINK), false);
});

test('minutes left are rounded up and end at 0', () => {
  assert.equal(minutesLeft(5 * 60000, 0), 5);
  assert.equal(minutesLeft(4 * 60000 + 1, 0), 5);
  assert.equal(minutesLeft(60000, 0), 1);
  assert.equal(minutesLeft(1, 0), 1);
  assert.equal(minutesLeft(0, 0), 0);
  assert.equal(minutesLeft(-5, 0), 0);
});

test('the QR code and the link are the same text, with one use and five minutes (desktop app)', () => {
  const link = desktop('phonelink.js');
  assert.match(link, /const PAIR_MS = 5 \* 60 \* 1000;/);
  assert.match(link, /return \{ uri: pairingUri\(/, 'startPairing hands out the link');
  // one use: once the person at the computer answered, the pairing is closed before the phone is added
  assert.match(link, /if \(pairing === held\) pairing = null;\s+if \(outcome !== 'allow'\)/);
  assert.match(link, /const session = held\.session \|\| '';/);
  assert.match(desktop('main.js'), /\{ \.\.\.p, qr: qrMatrix\(p\.uri\) \}/, 'the QR code is drawn from the same uri');
});

test('the page copies only on the click and never logs the link', () => {
  const src = read('components/PhoneSettings.jsx');
  assert.match(src, /onClick=\{copyLink\}/);
  const copyLink = src.slice(src.indexOf('const copyLink = async'), src.indexOf('const cancel ='));
  assert.match(copyLink, /copyPairLink\([^)]*pairing && pairing\.uri\)/);
  assert.equal((src.match(/copyLink\(/g) || []).length, 0, 'copyLink is not called from anywhere but the button');
  assert.doesNotMatch(src, /console\.\w+\(/);
  assert.doesNotMatch(read('utils/pairLink.js'), /console\.\w+\(/);
  // the button and the note are there only while the pairing is open
  assert.match(src, /\{left > 0 && pairing\.uri && \(/);
});

test('the button, the note and the error are there in every language', () => {
  const keys = ['Copy link', 'Copied',
    'Copied. Only open this link on your own phone. It works once and expires in {minutes} minutes.',
    'Copied. Only open this link on your own phone. It works once and expires in 1 minute.',
    'The link could not be copied.'];
  for (const c of ['zh', 'es', 'ar', 'fr', 'de', 'ja', 'tr', 'fa', 'it']) {
    const d = JSON.parse(read(`i18n/${c}.json`));
    for (const k of keys) {
      assert.ok(d[k] && d[k] !== k, `${c}: ${k}`);
      if (k.includes('{minutes}')) assert.ok(d[k].includes('{minutes}'), `${c}: placeholder`);
    }
  }
});
