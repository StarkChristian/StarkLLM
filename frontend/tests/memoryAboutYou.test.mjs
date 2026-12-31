// "What StarkLLM knows about you" (docs/design/proactive.md 5.2): the page also shows how to answer and the details
// for letters, read from where they live and changed there; it is renamed; memory stays written only by the user.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { aboutYouLines, shorten, ABOUT_CHARS } from '../src/utils/memoryAboutYou.js';
import { appSource } from './appSource.mjs';

const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');

test('the lines come from the settings and the letter details, empty where nothing is set', () => {
  const lines = aboutYouLines(
    { answer_language: 'fa', call_me: '  Hossein  Agha ', profile_context: 'I live in Graz.' },
    { full_name: 'Anna Weber', street: 'Musterstr. 1', postal_code: '8010', city: 'Graz', country: '' },
    (code) => ({ fa: 'Persian' }[code]),
  );
  assert.deepEqual(lines, { language: 'Persian', callMe: 'Hossein Agha', about: 'I live in Graz.', address: 'Anna Weber, Musterstr. 1, 8010 Graz' });
  assert.deepEqual(aboutYouLines({}, {}), { language: '', callMe: '', about: '', address: '' });
  assert.deepEqual(aboutYouLines(null, null), { language: '', callMe: '', about: '', address: '' });
});

test('a long "About you" text is shortened for a glance', () => {
  const long = 'word '.repeat(100);
  const s = shorten(long);
  assert.ok(s.length <= ABOUT_CHARS && s.endsWith('…'));
  assert.equal(shorten('short'), 'short');
});

test('the page is renamed, shows the two sections and sends changes to Settings', () => {
  const manager = read('../src/components/MemoryManager.jsx');
  const about = read('../src/components/MemoryAboutYou.jsx');
  const app = appSource();
  assert.match(manager, /t\('What StarkLLM knows about you'\)/);
  assert.match(manager, /<MemoryAboutYou token=\{token\} onOpenSettings=\{onOpenSettings\} \/>/);
  assert.match(about, /change\('instructions'\)/);
  assert.match(about, /change\('letters'\)/);
  assert.match(about, /onClick=\{\(\) => onOpenSettings\(section\)\}/);
  assert.match(about, /\/api\/v1\/auth\/me/);
  assert.match(about, /\/api\/v1\/letters\/profile/);
  assert.doesNotMatch(about, /method: '(PUT|POST|DELETE)'/, 'read here, changed where it lives');
  assert.match(app, /<MemoryManager[\s\S]*?onOpenSettings=\{\(section\) => \{ setShowMemoryManager\(false\); setSettingsSection\(section\);/);
});
