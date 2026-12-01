// The state of the fully offline switch is above every page, and what needs the internet says why it is off.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (f) => fs.readFileSync(path.join(src, f), 'utf8');

test('the banner is rendered once, above all views, not inside one of them', () => {
  const app = read('App.jsx');
  const banners = [...app.matchAll(/<OfflineBanner /g)];
  assert.equal(banners.length, 1);
  const row = app.indexOf('className="app-row"');
  const main = app.indexOf('className="app-main"');
  assert.ok(row > 0 && banners[0].index < row && row < main, 'above the sidebar and the page');
  for (const v of ['dashboard', 'inbox', 'knowledge-base', 'settings', 'chat']) {
    assert.ok(app.indexOf(`{activeView === '${v}' && (`) > main, v);
  }
  const css = read('a11y.css');
  assert.match(css, /\.app-row \{[^}]*min-height: 0/);
  assert.doesNotMatch(read('components/Sidebar.module.css'), /height: 100vh/, 'the sidebar ends at the window, not below it');
});

test('the texts say what the switch does: new connections are refused, other programs are not covered', () => {
  for (const f of ['components/OfflineBanner.jsx', 'components/PrivacyPanel.jsx']) {
    const s = read(f);
    assert.match(s, /refuses new connections to the internet and to other devices/, f);
    assert.match(s, /Other programs and the operating system are not controlled by this switch/, f);
  }
  const all = fs.readdirSync(path.join(src, 'components')).filter((f) => f.endsWith('.jsx')).map((f) => read(`components/${f}`)).join('\n');
  for (const promise of [/t\('[^']*nothing leaves/i, /100% Private/, /t\('[^']*completely offline/i]) assert.doesNotMatch(all, promise);
});

test('web, video, repository and model downloads are off while offline, with a sentence that says why', () => {
  const doc = read('components/DocumentManager.jsx');
  for (const kind of ['web', 'youtube', 'github']) {
    const at = doc.indexOf(`setActiveConnector(activeConnector === '${kind}' ? null : '${kind}')`);
    assert.match(doc.slice(at, at + 260), /disabled=\{offline\}[\s\S]*aria-describedby/, kind);
    assert.ok(doc.includes(`{activeConnector === '${kind}' && !offline && (`), `${kind}: an open form closes too`);
  }
  assert.ok(doc.includes('id="connectors-offline"'));
  assert.doesNotMatch(doc.slice(doc.indexOf("'note' ? null : 'note'"), doc.indexOf("'note' ? null : 'note'") + 120), /disabled=\{offline\}/, 'a note needs no internet');
  const hub = read('components/ModelHubModal.jsx');
  assert.ok(hub.includes('id="models-offline"'));
  assert.equal([...hub.matchAll(/disabled=\{[^}]*\|\| offline\}/g)].length, 3, 'the field and both download buttons');
  assert.match(hub, /if \(!target \|\| offline\) return;/);
  const app = read('App.jsx');
  for (const c of ['<DocumentManager', '<ModelHubModal']) assert.match(app.slice(app.indexOf(c), app.indexOf(c) + 700), /offline=\{offline\}/, c);
});

test('closing acts at once, opening asks first with the focus on "keep closed"', () => {
  const p = read('components/PrivacyPanel.jsx');
  assert.match(p, /const toggle = \(\) => \(offline \? setAsking\(true\) : change\(\)\);/);
  assert.match(p, /onConfirm=\{change\} onCancel=\{\(\) => setAsking\(false\)\}/);
  assert.match(p, /cancelLabel=\{t\('Keep closed'\)\}/);
  assert.match(read('components/ConfirmDialog.jsx'), /onClick=\{onCancel\} data-autofocus/);
});
