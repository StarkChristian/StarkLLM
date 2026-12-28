// "Check the photo" before a picture is read (src/utils/photoCoach.js, backend services/photo_quality.py)
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const read = (p) => fs.readFileSync(new URL(p, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const src = read('../src/utils/photoCoach.js').replace("import { t } from '../i18n';", "const t = (x) => 'T:' + x;");
const { isPhoto, photoProblems, coachText, coachLabels } = await import('data:text/javascript,' + encodeURIComponent(src));

const file = (name, size = 1000) => new File([new Uint8Array(size)], name);
const answering = (status, body, calls = []) => async (url, init) => {
  calls.push([url, init]);
  return { ok: status === 200, status, json: async () => body };
};

test('only pictures are looked at', () => {
  for (const n of ['Brief.jpg', 'scan.JPEG', 'a.png', 'b.webp', 'fax.tif', 'fax.tiff']) assert.ok(isPhoto(n), n);
  for (const n of ['brief.pdf', 'notes.txt', 'memo.m4a', 'jpg', '', null]) assert.ok(!isPhoto(n), String(n));
});

test('the engine names the problems; the first one is said, in the user\'s language', async () => {
  const calls = [];
  const problems = await photoProblems(file('Foto.jpg'), { Authorization: 'Bearer x' }, answering(200, { problems: ['dark', 'blurry'] }, calls));
  assert.deepEqual(problems, ['dark', 'blurry']);
  assert.equal(calls[0][0], '/api/v1/photo-quality/check');
  assert.equal(calls[0][1].method, 'POST');
  assert.equal(coachText(problems), 'T:The photo is too dark. Please take it again in more light.');
  for (const p of ['bright', 'blurry', 'small', 'tilted']) assert.match(coachText([p]), /^T:The (photo|page) /);
  for (const p of ['cut', 'shadow']) assert.match(coachText([p]), /^T:Part of the page /);
  assert.match(coachText(['cut', 'shadow']), /cut off/);
  assert.equal(coachText([]), '');
  assert.deepEqual(coachLabels(), { title: 'T:Check the photo', use: 'T:Use anyway', other: 'T:Choose another' });
});

test('never in the way: other files, an older engine, no connection or a word not known here say nothing', async () => {
  const calls = [];
  assert.deepEqual(await photoProblems(file('brief.pdf'), {}, answering(200, { problems: ['dark'] }, calls)), []);
  assert.deepEqual(await photoProblems(file('leer.jpg', 0), {}, answering(200, { problems: ['dark'] }, calls)), []);
  assert.equal(calls.length, 0);
  assert.deepEqual(await photoProblems(file('a.jpg'), {}, answering(404, { detail: 'Not Found' })), []);
  assert.deepEqual(await photoProblems(file('a.jpg'), {}, async () => { throw new Error('offline'); }), []);
  assert.deepEqual(await photoProblems(file('a.jpg'), {}, answering(200, { problems: ['upside-down', 'small'] })), ['small']);
  assert.deepEqual(await photoProblems(file('a.jpg'), {}, answering(200, {})), []);
});

test('every text is in all fourteen languages', () => {
  const keys = [...src.matchAll(/t\('([^']+)'\)/g)].map((m) => m[1]);
  assert.equal(keys.length, 10);
  for (const lang of ['de', 'es', 'fr', 'it', 'tr', 'zh', 'ja', 'ar', 'fa', 'pt', 'ru', 'hi', 'id']) {
    const texts = JSON.parse(read(`../src/i18n/${lang}.json`));
    for (const k of keys) assert.ok(texts[k] && texts[k] !== k, `${lang}: ${k}`);
  }
});

test('the upload asks before it sends a picture, and the dialog is on every page', () => {
  const app = read('../src/App.jsx');
  const upload = app.slice(app.indexOf('const handleFileUpload = async'));
  assert.ok(upload.indexOf('photoCoach.ok(file, handleFileUpload)') < upload.indexOf('/upload`'));
  // under the top bar and the engine line, so both stay first on every page
  assert.match(app, /<PrivacyBar [^\n]*\/>\n\s*<EngineRestartLine \/>\n\s*\{photoCoach\.dialog\}/);
});
