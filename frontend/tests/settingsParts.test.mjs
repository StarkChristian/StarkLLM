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
    const row = s.id === 'provider' ? '<ProviderRow' : s.id === 'search-key' ? '<SearchKeyRow' : s.id === 'model' ? '<ModelRow' : `<SettingRow id="${s.id}"`;
    assert.ok((s.expert ? experts : before).includes(row), s.id);
    assert.equal((s.expert ? before : experts).includes(row), false, s.id);
  }
  assert.match(parts, /<details className=\{styles\.experts\} ref=\{box\}>/);   // closed: no open attribute
});

test('in the topics of the other pages, what only experts need is in their closed part', () => {
  const closed = (f) => { const s = read(`components/${f}.jsx`); return s.slice(s.indexOf('<Experts'), s.indexOf('</Experts>')); };
  assert.match(closed('ConnectionsPanel'), /data-setting="mcpb-file"[\s\S]*data-setting="call-log"/);
  assert.match(closed('OtherAppsPanel'), /data-setting="app-addresses"/);
  assert.match(closed('SettingsLocalTools'), /id="tool-host"[\s\S]*id="builtin-tools"[\s\S]*data-setting="tool-servers"/);
  assert.match(closed('SettingsDocumentSearch'), /SWITCHES\.map/);
  assert.match(closed('PhoneSettings'), /id="phone-direct"[\s\S]*id="router-port"/);
  assert.match(closed('ProtectionSettings'), /id="locked-index"/);
  assert.match(closed('Settings'), /<BackupRestoreSettings/);
  // what waits for an answer there opens it: a .mcpb file that was opened with StarkLLM, the set-up after a new key
  assert.match(closed('ConnectionsPanel'), /open=\{Boolean\(bundle \|\| bundleError\)\}/);
  assert.match(closed('OtherAppsPanel'), /open=\{Boolean\(newKey\)\}/);
});

test('choosing an online AI changes nothing until its form is saved; back to this PC applies at once', () => {
  const choose = answers.slice(answers.indexOf('const choose = '), answers.indexOf('const submit = '));
  assert.match(choose, /value === 'pc' && isOnline\) saved\.save\('provider', gen\.useLocal\)/);
  assert.equal(choose.includes('useOnline'), false);
  assert.match(answers, /onSubmit=\{\(e\) => \{ e\.preventDefault\(\); saved\.save\('provider', submit\); \}\}/);
});

// docs/cloud-key.md: the key goes to the key store of the computer, this page never shows or stores it
test('the key of an online AI goes through the key store, and a key that is not kept changes nothing', () => {
  assert.match(answers, /<CloudKeyField token=\{token\} address=\{form\.baseUrl\} value=\{newKey\} onChange=\{setNewKey\}/);
  const use = generation.slice(generation.indexOf('const useOnline = '), generation.indexOf('return {\n    me'));
  assert.ok(use.indexOf("await saveKey(token, newKey, form.baseUrl)) return 'key'") < use.indexOf('keepOnline('), use);
  assert.ok(use.includes('saveKey('));
  assert.doesNotMatch(answers + generation, /llm_api_key|apiKey/);
});

test('one value that is saved does not set the others back', () => {
  assert.match(generation, /values\.current = \{ \.\.\.values\.current, \.\.\.change \}/);
  assert.match(generation, /if \(!values\.current\) return false;/);   // nothing is saved before the account is loaded
});

test('a change of a slider is saved even when the page is left right after it', () => {
  const leave = parts.slice(parts.indexOf('const map = waiting.current;'));
  assert.match(leave, /clearTimeout\(timer\); Promise\.resolve\(\)\.then\(work\)/);
});

test('a slider that is saved a moment later saves the newest values, not those of its time', () => {
  // "Reset" or a switch right after a slider was set back by the value that waited
  assert.match(answers, /later\(id, \(\) => gen\.put\(\)\)/);
  assert.match(answers, /\(now \? save : later\)\(id, chat\.put\)/);
  assert.match(answers, /const put = async \(\) => \{[^}]*body: JSON\.stringify\(latest\.current\)/);
  assert.match(answers, /const show = \(change\) => \{ latest\.current = \{ \.\.\.latest\.current, \.\.\.change \}/);
  const show = generation.slice(generation.indexOf('const show = '), generation.indexOf('// The model the chat uses'));
  assert.match(show, /values\.current = \{ \.\.\.values\.current, \.\.\.change \}/);
});
