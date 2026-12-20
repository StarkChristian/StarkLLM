// A question of a paired phone that used the web: the chat on this PC says so, also when the search found nothing
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = (f) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');

test('the mark of the engine reaches the sources line, which is shown for it alone too', () => {
  assert.match(read('App.jsx'), /webByPhone: m\.sources\.web_by_phone === true/);
  const area = read('components/ChatArea.jsx');
  assert.match(area, /\|\| msg\.webByPhone \|\| msg\.cloudHost/);
  assert.match(area, /\{msg\.webByPhone && \([\s\S]{0,260}t\('Web search, asked for on the phone'\)/);
});
