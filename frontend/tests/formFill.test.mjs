// "Fill in" of a PDF form: what the engine proposes from the user's memories stands in the boxes when the list opens.
// The boxes are drawn before the proposals arrive, so a box that is still empty must not count as one the user
// emptied. The real component is drawn here (tests/ui/form-fill.jsx) into a small stand-in of a page.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { build } from 'vite';
import react from '@vitejs/plugin-react';
import { miniPage } from './ui/miniDom.mjs';

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const out = fs.mkdtempSync(path.join(os.tmpdir(), 'form-fill-'));
test.after(() => fs.rmSync(out, { recursive: true, force: true }));

await build({
  root, configFile: false, logLevel: 'error', publicDir: false, plugins: [react()], ssr: { noExternal: true },
  build: { ssr: path.join(root, 'tests/ui/form-fill.jsx'), outDir: out, emptyOutDir: true, minify: false, rollupOptions: { output: { entryFileNames: 'form.mjs' } } },
});
const page = miniPage();
const { formIn } = await import(pathToFileURL(path.join(out, 'form.mjs')));

const box = (id, label) => ({ id, kind: 'text', name: id, tooltip: label, label, value: '', page: 1 });
const form = { fields: [box('first', 'First name'), box('town', 'Town'), box('rooms', 'Rooms')] };
const line = (id, kind, value, text) => ({ id, kind, value, source: value ? { type: 'memory', id: `m-${id}`, text } : null, check: false, other_person: false, guessed: false });
const known = [line('first', 'first_name', 'Anna', 'My first name: Anna'), line('town', 'city', 'Sampletown', 'My town: Sampletown')];

const inputs = (node = page) => [...(node.localName === 'input' ? [node] : []), ...(node.children || []).flatMap((c) => inputs(c))];
const values = () => inputs().map((i) => i.value ?? '');
const until = async (done) => { for (let i = 0; i < 200 && !done(); i += 1) await new Promise((r) => setTimeout(r, 10)); };
const type = (input, value) => input[Object.keys(input).find((k) => k.startsWith('__reactProps$'))].onChange({ target: { value } });

test('the proposals from memory stand in the boxes, also in one the model is asked about later', async () => {
  let answerGuess;
  globalThis.fetch = async (url) => {
    if (String(url).includes('guess=true')) await new Promise((r) => { answerGuess = r; });
    const proposals = [...known, String(url).includes('guess=true') ? { ...line('rooms', 'rooms', '3', 'My rooms: 3'), guessed: true } : line('rooms', null, null)];
    return new Response(JSON.stringify({ proposals, memory: true, guessed: String(url).includes('guess=true') ? 1 : 0 }), { status: 200 });
  };
  const close = formIn(page, form);
  await until(() => values()[0] === 'Anna' && answerGuess);
  assert.deepEqual(values(), ['Anna', 'Sampletown', '']);
  assert.match(page.textContent, /My first name: Anna/);

  // what the user types stays when the second answer comes; the other boxes take it over
  type(inputs()[1], 'Othertown');
  await until(() => values()[1] === 'Othertown');
  answerGuess();
  await until(() => values()[2] === '3');
  assert.deepEqual(values(), ['Anna', 'Othertown', '3']);
  close();
});
