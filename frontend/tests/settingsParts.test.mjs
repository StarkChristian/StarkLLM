// The pages of Settings that draw their own rows: expert settings stand in the closed part, values apply at once, and an
// online AI is used only after its form was saved.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { SETTINGS } from '../src/utils/settingsRegister.js';

const read = (f) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
const answers = read('components/SettingsAnswers.jsx');
const parts = read('components/SettingsParts.jsx');
const generation = read('hooks/useGeneration.js');

test('what only experts need is in the closed part of the page, the rest is not', () => {
  const page = answers.slice(answers.indexOf('export default function SettingsAnswers'));
  const experts = page.slice(page.indexOf('<Experts'), page.indexOf('</Experts>'));
  const before = page.slice(0, page.indexOf('<Experts'));
  for (const s of SETTINGS.filter((x) => x.page === 'answers' && ['model', 'chat'].includes(x.old))) {
    const row = s.id === 'provider' ? '<ProviderRow' : s.id === 'model' ? '<ModelRow' : `<SettingRow id="${s.id}"`;
    assert.ok((s.expert ? experts : before).includes(row), s.id);
    assert.equal((s.expert ? before : experts).includes(row), false, s.id);
  }
  assert.match(parts, /<details className=\{styles\.experts\}>/);   // closed: no open attribute
});

test('choosing an online AI changes nothing until its form is saved; back to this PC applies at once', () => {
  const choose = answers.slice(answers.indexOf('const choose = '), answers.indexOf('const field = '));
  assert.match(choose, /value === 'pc' && isOnline\) saved\.save\('provider', gen\.useLocal\)/);
  assert.equal(choose.includes('useOnline'), false);
  assert.match(answers, /onSubmit=\{\(e\) => \{ e\.preventDefault\(\); saved\.save\('provider', \(\) => gen\.useOnline\(form\)\); \}\}/);
});

test('one value that is saved does not set the others back', () => {
  assert.match(generation, /values\.current = \{ \.\.\.values\.current, \.\.\.change \}/);
  assert.match(generation, /if \(!values\.current\) return false;/);   // nothing is saved before the account is loaded
});

test('a change of a slider is saved even when the page is left right after it', () => {
  const leave = parts.slice(parts.indexOf('const map = waiting.current;'));
  assert.match(leave, /clearTimeout\(timer\); Promise\.resolve\(\)\.then\(work\)/);
});
