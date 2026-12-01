// Settings: home networks are confirmed in the app after a question, and shown with words.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src', 'components');
const s = fs.readFileSync(path.join(src, 'HomeNetworks.jsx'), 'utf8');

test('confirming asks first, with the focus on no; only the question confirms', () => {
  assert.equal([...s.matchAll(/bridge\.confirm\(/g)].length, 1);
  assert.match(s, /onConfirm=\{\(\) => \{ take\(bridge\.confirm\(asking\.id\)\)/);
  assert.match(s, /onClick=\{\(\) => setAsking\(n\)\}/);
  assert.match(s, /cancelLabel=\{t\('No'\)\}/);
});

test('a public network has no button, only the reason; a browser shows nothing', () => {
  assert.match(s, /: n\.allowed && <button/);
  assert.match(s, /!n\.allowed && <span/);
  assert.match(s, /if \(!bridge \|\| !data\) return null;/);
  assert.match(fs.readFileSync(path.join(src, 'PrivacyPanel.jsx'), 'utf8'), /<HomeNetworks \/>/);
});
