import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../..', import.meta.url));
const read = (p) => fs.readFileSync(path.join(root, p), 'utf8');

// the module with a t() that fills the values in, so the test sees the text as the chat shows it
async function load() {
  const src = read('frontend/src/utils/n8nTutor.js').replace("import { t as tUi } from '../i18n';", "const tUi = (x, v = {}) => x.replace(/\\{(\\w+)\\}/g, (m, k) => v[k]);");
  return import('data:text/javascript;base64,' + Buffer.from(src).toString('base64'));
}

const OFFER = { template: 'news_text', values: { time: '07:00', url: 'https://www.tagesschau.de/xml/rss2/', name: 'Morning news' }, base: 'http://127.0.0.1:5678' };

test('the task names the address of n8n, so the browser may work there (desktop/local-allow.js)', async () => {
  const { tutorTaskText } = await load();
  const text = tutorTaskText(OFFER);
  assert.ok(text.includes('http://127.0.0.1:5678'), text);
  assert.ok(text.includes('07:00') && text.includes('https://www.tagesschau.de/xml/rss2/'), text);
});

test('the offer comes from the desktop app; without it, or when it is broken, the card runs as before', async () => {
  const { tutorOfferFor } = await load();
  globalThis.window = {};
  assert.equal(await tutorOfferFor({}, 'news'), null);
  let seen = null;
  globalThis.window = { starkllmDesktop: { n8n: { tutorOffer: async (args, asked) => { seen = { args, asked }; return { offer: OFFER }; } } } };
  assert.deepEqual(await tutorOfferFor({ name: 'x' }, 'news at 7'), OFFER);
  assert.deepEqual(seen, { args: { name: 'x' }, asked: 'news at 7' });
  globalThis.window = { starkllmDesktop: { n8n: { tutorOffer: async () => ({ offer: { template: 'news_text' } }) } } };
  assert.equal(await tutorOfferFor({}, ''), null);
  globalThis.window = { starkllmDesktop: { n8n: { tutorOffer: async () => { throw new Error('no handler'); } } } };
  assert.equal(await tutorOfferFor({}, ''), null);
  delete globalThis.window;
});

test('the tool card asks before it runs a create by itself, and the editor choice starts the tutor', () => {
  const card = read('frontend/src/components/ToolCallCard.jsx');
  assert.match(card, /tutorOfferFor\(/);
  assert.match(card, /!policy \|\| tutor \|\| !policy\.sessionAllowed/);
  const app = read('frontend/src/App.jsx');
  assert.match(app, /onTutor: busy \|\| offline \? null : \(offer, lang\) => handleWebTask\(tutorTaskText\(offer\), \{ tutor: \{ \.\.\.offer, lang \} \}\)/);
  assert.match(app, /retry && retry\.tutor \? \{ tutor: retry\.tutor \} : \{\}/);
});
