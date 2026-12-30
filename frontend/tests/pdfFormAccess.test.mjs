import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

// The form panels (FormFields, FormFill, FormPreview, FormRemember) for screen readers, the keyboard and light themes.
const read = (name) => fs.readFileSync(new URL(`../src/components/${name}`, import.meta.url), 'utf8');

test('the form panel takes its colours from the theme, so it can be read in light themes too', () => {
  const css = read('FormFields.module.css');
  // the only fixed colour left is the white behind a page picture (a page of paper)
  const fixed = css.match(/#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)/g) || [];
  assert.deepEqual(fixed, ['#fff']);
  assert.match(css, /\.page \{[^}]*background: #fff;/);
  assert.match(css, /var\(--text-primary\)/);
  assert.match(css, /var\(--danger-text\)/);
});

test('a button that works keeps the focus: it says it is busy instead of being switched off', () => {
  for (const name of ['FormFields.jsx', 'FormFill.jsx', 'FormPreview.jsx', 'FormRemember.jsx']) {
    const source = read(name);
    assert.ok(!/\sdisabled=\{/.test(source), `${name}: no disabled button`);
    assert.match(source, /aria-disabled=\{/, name);
  }
  const fill = read('FormFill.jsx');
  assert.match(fill, /inputs\.current\[id\]\?\.focus\(\)/);   // after "Use" the focus goes to the box
  assert.match(read('FormRemember.jsx'), /el\.focus\(\)/);     // after saving, to the line that says so
  const viewer = read('DocumentViewerModal.jsx');
  assert.match(viewer, /ref=\{titleRef\} tabIndex=\{-1\}/);      // after opening the filled copy, to its title
  assert.match(viewer, /onOpen=\{openCopy\}/);
});

test('the answer is read once when it is complete, not word by word, and status lines are always there', () => {
  const fields = read('FormFields.jsx');
  assert.ok(!/aria-live/.test(fields));
  assert.match(fields, /<p className="sr-only" role="status">\{state === 'done' \? answer : ''\}<\/p>/);
  const fill = read('FormFill.jsx');
  assert.equal((fill.match(/role="status"/g) || []).length, 1);
  assert.ok(!/role="status">…/.test(fill + read('FormPreview.jsx')));
  assert.ok(!/role="status"/.test(read('FormRemember.jsx')));
});

test('what StarkLLM says about a box is read with the box and with its "Use" button', () => {
  const fill = read('FormFill.jsx');
  assert.match(fill, /'aria-describedby': describedBy/);
  assert.match(fill, /'aria-required': f\.required \|\| undefined/);
  assert.equal((fill.match(/id=\{metaId\}/g) || []).length, 4);   // check, from memory, too long, not known
  assert.match(fill, /describedBy=\{checking \|\| fromMemory \|\| unknown \|\| tooLong \? metaId : undefined\}/);
  assert.match(fill, /aria-describedby=\{metaId\} onClick=\{\(\) => use\(/);
});

test('a choice in the list is the current one, and a button whose words change is not also "pressed"', () => {
  const fields = read('FormFields.jsx');
  assert.match(fields, /aria-current=\{f\.id === chosen \? 'true' : undefined\}/);
  assert.ok(!/aria-pressed/.test(fields));
  assert.ok(!/aria-pressed=\{showForm\}/.test(read('DocumentViewerModal.jsx')));
});

test('a name box asked again later is "not known", not said to be about another person', () => {
  const fill = read('FormFill.jsx');
  assert.match(fill, /p\.other_person && !p\.asked_again \? t\('About another person: please type it'\) : t\('Not known: please type it'\)/);
});
