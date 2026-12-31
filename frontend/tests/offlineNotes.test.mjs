// While the privacy switch is not on Connected (Offline or Confidential, #380), what needs the internet in Documents
// and in the Model Hub is off, and a sentence says why (not only a greyed button).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { appSource } from './appSource.mjs';

const src = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src');
const read = (f) => fs.readFileSync(path.join(src, f), 'utf8');
const LANGS = ['zh', 'es', 'ar', 'fr', 'de', 'ja', 'tr', 'fa', 'it'];
const NOTES = [
  'Reading web pages, videos and repositories from the internet is off while StarkLLM is fully offline. Notes and files work as usual.',
  'Downloading models is off while StarkLLM is fully offline. Models that are already on this computer can be used.'
];

test('Documents: web, video and repository buttons are off while offline, with a sentence that says why', () => {
  const doc = read('components/DocumentManager.jsx');
  for (const kind of ['web', 'youtube', 'github']) {
    const at = doc.indexOf(`setActiveConnector(activeConnector === '${kind}' ? null : '${kind}')`);
    assert.ok(at > 0, kind);
    assert.match(doc.slice(at, at + 200), /disabled=\{offline\}\s*aria-describedby=\{offline \? 'connectors-offline' : undefined\}/, kind);
    assert.ok(doc.includes(`{activeConnector === '${kind}' && !offline && (`), `${kind}: a form that was open closes too`);
  }
  assert.ok(doc.includes('id="connectors-offline"'));
  assert.ok(doc.includes(`t('${NOTES[0]}')`));
  const note = doc.indexOf("'note' ? null : 'note'");
  assert.doesNotMatch(doc.slice(note, note + 120), /disabled=\{offline\}/, 'a note needs no internet');
});

test('Model Hub: the field and both download buttons are off while offline, and a download is never started', () => {
  const hub = read('components/ModelHubModal.jsx');
  assert.ok(hub.includes('id="models-offline"'));
  assert.ok(hub.includes(`t('${NOTES[1]}')`));
  assert.equal([...hub.matchAll(/disabled=\{[^}]*\|\| offline\}/g)].length, 3, 'the field and both download buttons');
  assert.match(hub, /if \(!target \|\| offline\) return;/);
  // deleting or choosing a model on this PC needs no internet
  assert.doesNotMatch(hub.slice(hub.indexOf('handleDeleteModel(m.name)'), hub.indexOf('handleDeleteModel(m.name)') + 80), /offline/);
});

test('App passes the switch: offline means "not Connected", so Confidential counts too', () => {
  const app = appSource();
  assert.match(app, /const offline = privacyLevel !== 'connected';/);
  for (const c of ['<DocumentManager', '<ModelHubModal']) {
    const at = app.indexOf(c);
    assert.match(app.slice(at, app.indexOf('/>', at)), /offline=\{offline\}/, c);
  }
});

test('both notes are translated into every language', () => {
  for (const code of LANGS) {
    const dict = JSON.parse(read(`i18n/${code}.json`));
    for (const n of NOTES) {
      assert.ok(dict[n] && dict[n] !== n, `${code}: ${n.slice(0, 40)}`);
    }
  }
});

test('the Model Hub can be closed during a download: the privacy switch lies under it', () => {
  const hub = read('components/ModelHubModal.jsx');
  assert.match(hub, /if \(e\.key !== 'Escape'\) return;[^}]*else onClose\(\);/);
  assert.doesNotMatch(hub, /if \([^)]*pullingModel[^)]*\) return;[^}]*onClose/);
  const at = hub.search(/className=\{styles\.closeBtn\} *\r?\n/);
  assert.ok(at > 0);
  assert.doesNotMatch(hub.slice(at, hub.indexOf('</button>', at)), /disabled/);
  assert.doesNotMatch(hub, /!pullingModel && onClose\(\)/);
  // a model that finishes while the window is closed does not change the model of the open chat
  assert.match(hub, /if \(onModelSelect && !isUncensoredName\(target\) && \(openRef\.current \|\| !currentModel\)\)/);
});

test('a download the switch ended says so in the language of the app, without the English sentence of the engine', () => {
  const hub = read('components/ModelHubModal.jsx');
  const at = hub.indexOf("console.error('Pull failed:'");
  const part = hub.slice(at, hub.indexOf('} finally {', at));
  assert.match(part, /offlineRef\.current \|\| \/\^Fully offline mode is on:\//);
  assert.ok(part.indexOf(`t('${NOTES[1]}')`) > 0 && part.indexOf(`t('${NOTES[1]}')`) < part.indexOf("t('Download failed: {error}'"));
});
