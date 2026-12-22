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

test('a malformed create gets the same offer first; it is created only on the click, or when there is no offer', async () => {
  const { offerOrCreate } = await load();
  const run = async (offer, ok = true) => {
    const seen = [];
    globalThis.window = { starkllmDesktop: { n8n: { tutorOffer: async (args, asked) => { seen.push(['asked', args, asked]); return { offer }; } } } };
    const bridge = { check: async (name) => { seen.push(['check', name]); return { ok }; } };
    const end = await offerOrCreate({ bridge, chatId: 1, content: false, asked: 'news at 7', show: (o) => seen.push(['show', o]), create: async () => { seen.push(['create']); } });
    return [end, seen];
  };
  const check = ['check', 'ext__n8n__create_workflow_simple'];
  assert.deepEqual(await run(OFFER), ['offered', [check, ['asked', {}, 'news at 7'], ['show', OFFER]]], 'nothing is created');
  assert.deepEqual(await run(null), ['created', [check, ['asked', {}, 'news at 7'], ['create']]]);
  // the tool is off or n8n is not connected: no offer; the desktop app refuses the call itself
  assert.deepEqual(await run(OFFER, false), ['created', [check, ['create']]]);
  delete globalThis.window;
});

test('a malformed create is known by its name, also after the name of a step', async () => {
  const { isCreateCall } = await import('../src/utils/toolCallJson.js');
  for (const raw of ['{"name": "create_workflow_simple", "arg', '{"name":"ext__n8n__create_workflow_simple"', '{"steps":[{"name":"Set"}], "name": "create_workflow_simple"']) assert.ok(isCreateCall(raw), raw);
  for (const raw of ['{"name": "run_workflow"', '', null]) assert.ok(!isCreateCall(raw));
});

test('no path of the card creates past the offer: malformed calls, and cards shown while the answer is being written', () => {
  const card = read('frontend/src/components/ToolCallCard.jsx');
  // the one place that creates for a malformed call comes after the offer, in the same effect
  assert.equal(card.split("bridge.call('ext__n8n__create_workflow_simple'").length, 2);
  assert.match(card, /if \(!brokenGo && asked && isCreateCall\(rawCallText\)\) \{[\s\S]{0,120}tutorAsked\.current = true;\s+offerOrCreate\([\s\S]{0,160}create: \(\) => setBrokenGo\(true\) \}\);\s+return;\s+\}\s+sentRef\.current = true;[\s\S]+bridge\.call\('ext__n8n__create_workflow_simple'/);
  assert.match(card, /if \(isBrokenJson && tutor\) \{[\s\S]{0,260}<N8nTutorChoice/);
  // onTutor is null while the answer is being written (App.jsx busy): it must not decide about the offer
  assert.doesNotMatch(card, /if \(onTutor && isLatest/);
  assert.match(card, /if \(n8nAction === 'create_workflow_simple' && !tutorAsked\.current\) return;/);
  assert.match(read('frontend/src/components/N8nTutorChoice.jsx'), /onClick=\{onEditor\} disabled=\{!onEditor\}/);
});

test('the tool card asks before it runs a create by itself, and the editor choice starts the tutor', () => {
  const card = read('frontend/src/components/ToolCallCard.jsx');
  assert.match(card, /tutorOfferFor\(/);
  // what the user changed in the card, and the tick after foreign content, count for the editor as for the background
  assert.match(card, /await tutorOfferFor\(JSON\.parse\(editedArgs\), asked\);\s+if \(!offer\) \{ setTutor\(null\); return; \}/);
  assert.match(card, /onEditor=\{jsonError \|\| blockedByCheck \? null : tutorInEditor\}/);
  assert.match(card, /!policy \|\| tutor \|\| !policy\.sessionAllowed/);
  const app = read('frontend/src/App.jsx');
  assert.match(app, /onTutor: busy \|\| offline \? null : \(offer, lang\) => handleWebTask\(tutorTaskText\(offer\), \{ tutor: \{ \.\.\.offer, lang \} \}\)/);
  assert.match(app, /return state\.built \? 'done' : state\.status;/);
  assert.match(app, /retry && retry\.tutor \? \{ tutor: retry\.tutor \} : \{\}/);
});
