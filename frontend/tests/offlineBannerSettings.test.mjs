// The banner "Fully offline" / "Confidential" above the chat leads to Settings > Privacy and permissions, where the
// switch is explained and set; and "Settings" on the start-problem page of the desktop app opens the settings at once.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const read = (rel) => fs.readFileSync(new URL(`../src/${rel}`, import.meta.url), 'utf8');

test('the offline banner has a button that opens Settings > Privacy and permissions', () => {
  const banner = read('components/OfflineBanner.jsx');
  assert.match(banner, /onOpenSettings && <button type="button"[^>]*onClick=\{onOpenSettings\}>\{t\('Settings'\)\}<\/button>/);
  const app = read('App.jsx');
  assert.match(app, /<OfflineBanner offline=\{offline\} level=\{privacyLevel\} onOpenSettings=\{\(\) => \{ setSettingsSection\('privacy'\); setSettingsKey\(\(k\) => k \+ 1\); setActiveView\('settings'\); \}\} \/>/);
});

test('the page opens the settings the desktop app asks for at its start, once', () => {
  const app = read('App.jsx');
  assert.match(app, /d\.wantedSettings\(\)\.then\(\(section\) => \{ if \(section\) \{ setSettingsSection\(section\); setSettingsKey\(\(k\) => k \+ 1\); setActiveView\('settings'\); \} \}\)/);
});
