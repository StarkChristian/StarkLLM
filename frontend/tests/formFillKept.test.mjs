import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

// "Fill in" and "Back to the boxes" switch between the two views of a form. What the user typed into the boxes is
// held by FormFill: it must stay mounted (only hidden) after it was opened once, else the values are gone.
const fields = fs.readFileSync(new URL('../src/components/FormFields.jsx', import.meta.url), 'utf8');

test('the filling stays mounted when the user goes back to the boxes', () => {
  assert.match(fields, /\{fillOpened && fields\.length > 0 && \(\s*<div hidden=\{!filling\}>\s*<FormFill /);
  assert.ok(!/\{filling && fields\.length > 0 && \(\s*<FormFill/.test(fields), 'not unmounted when it is hidden');
});

test('it is mounted only from the first "Fill in" on: opening a form fetches no proposals before that', () => {
  assert.match(fields, /onClick=\{\(\) => \{ setFillOpened\(true\); setFilling\(\(v\) => !v\); \}\}/);
});
