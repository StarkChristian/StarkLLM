// "What else can I do?" in the help centre (components/WhatElse.jsx, utils/whatElse.js): three things besides
// documents, each opening a help article that exists in every help language, and no promises about safety.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { WHAT_ELSE } from '../src/utils/whatElse.js';

const src = (p) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const HELP = new URL('../help/', import.meta.url);
const LANGS = readdirSync(HELP, { withFileTypes: true }).filter((e) => e.isDirectory()).map((e) => e.name);

test('web tasks, n8n and the phone, in this order', () => {
  assert.deepEqual(WHAT_ELSE.map((w) => w.id), ['web-tasks', 'n8n', 'phone']);
});

test('every link opens a help article (and its section) that exists in every help language', () => {
  assert.ok(LANGS.length >= 10, LANGS.join(','));
  for (const { help } of WHAT_ELSE) {
    const [id, anchor] = help.split('#');
    for (const lang of LANGS) {
      const file = new URL(`${lang}/${id}.md`, HELP);
      assert.ok(existsSync(file), `${lang}/${id}.md`);
      if (anchor) assert.ok(readFileSync(file, 'utf8').includes(`{#${anchor}}`), `${lang}/${id}.md has {#${anchor}}`);
    }
  }
});

test('the card is on the start page of the help centre and opens the article through the help centre', () => {
  const centre = src('components/HelpCentre.jsx');
  assert.match(centre, /<WhatElse onOpen=\{\(next\) => \{ const n = splitTopic\(next\); open\(n\.id, n\.anchor\); \}\} \/>/);
  const card = src('components/WhatElse.jsx');
  assert.match(card, /aria-labelledby="what-else-title"/);
  assert.match(card, /aria-describedby=\{`what-else-\$\{id\}`\}/, 'each title button is described by its sentence');
});

test('only what works today, and no claims of safety', () => {
  const texts = [...src('components/WhatElse.jsx').matchAll(/t\('([^']+)'\)/g)].map((m) => m[1]);
  assert.equal(texts.length, 8);
  assert.ok(texts.some((x) => x.startsWith('On Windows,')), 'web tasks say Windows');
  assert.ok(texts.some((x) => x.includes('stays off until you turn it on')), 'n8n is off until turned on');
  assert.ok(texts.some((x) => x.includes('asks you before important steps')), 'web tasks ask first');
  for (const x of texts) assert.doesNotMatch(x, /\b(safe|safely|secure|securely|guarantee)/i, x);
});
