// WCAG 1.4.10 (MSI, 2.7.1-t1): at 400 % zoom (356x220) the message box and Send were outside the window: the sidebar
// took 290 px of 356. The sizes themselves are measured in the browser (scripts/a11y-check.mjs, "400 % zoom").
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const read = (p) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');

test('a narrow window opens the sidebar over the page instead of beside it', () => {
  const css = read('src/a11y.css');
  const narrow = css.slice(css.indexOf('@media (max-width: 620px)'));
  assert.match(narrow, /\.app-nav \{ display: none; \}/);
  assert.match(narrow, /\.app-nav-open \{ display: flex; position: fixed;/);
  assert.match(narrow, /\.app-shell \{ flex-direction: column;/);
});

test('the button says what it does, and choosing something closes the sidebar', () => {
  const app = read('src/App.jsx');
  assert.match(app, /aria-expanded=\{navOpen\} aria-controls="app-nav"/);
  assert.match(app, /onViewChange=\{\(view\) => \{ (?:if \(view === 'settings'\) \{[^}]*\} )?setActiveView\(view\); setNavOpen\(false\); \}\}/);
  assert.match(app, /e\.key === 'Escape' && navOpen/);
});

test('the accessibility check measures 400 % zoom', () => {
  assert.match(read('scripts/a11y-check.mjs'), /\[356, 220, '400 % zoom'\]/);
});
