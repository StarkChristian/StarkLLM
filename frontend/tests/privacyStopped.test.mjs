// Closing the privacy switch (#380) ends transfers that run; Settings > Privacy and permissions says which, and the network
// log marks them "Ended by the switch".
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (f) => fs.readFileSync(path.join(src, f), 'utf8');

test('the panel lists what closing ended, and the log names a cut transfer', () => {
  const p = read('components/PrivacyPanel.jsx');
  assert.match(p, /if \(o === 'cut'\) return t\('Ended by the switch'\);/);
  assert.match(p, /useEffect\(\(\) => onLevelChange\(\(\) => setStopped\(lastStopped\(\)\)\), \[\]\);/);
  assert.match(p, /t\('Ended just now: \{list\}', \{ list: stopped\.map\(featureLabel\)\.join\(', '\) \}\)/);
  assert.match(p, /role="status" hidden=\{!\(offline && stopped\.length\)\}/);
});

test('the answer of the desktop app is kept before the level is announced', () => {
  const s = read('utils/privacy.js');
  assert.match(s, /const r = await d\.setPrivacyLevel\(level\);\s*keepStopped\(r\);/);
  assert.match(s, /const r = await d\.setOffline\(enabled\);\s*keepStopped\(r\);/);
  assert.match(s, /export const lastStopped = \(\) => stopped;/);
});

test('both texts are in every language', () => {
  for (const code of ['zh', 'es', 'ar', 'fr', 'de', 'ja', 'tr', 'fa', 'it']) {
    const dict = JSON.parse(read(`i18n/${code}.json`));
    for (const k of ['Ended by the switch', 'Ended just now: {list}']) {
      assert.ok(dict[k] && dict[k] !== k, `${code}: ${k}`);
    }
    assert.ok(dict['Ended just now: {list}'].includes('{list}'), code);
  }
});
