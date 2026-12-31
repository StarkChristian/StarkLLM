import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

// The menus under an answer ("Go back or start a new chat from here", "Save this answer") lie in the row of the
// actions, which makes its own layer: the row itself has to be above the buttons beside the chat while a menu is open.
const css = readFileSync(new URL('../src/components/ChatArea.module.css', import.meta.url), 'utf8');
const rule = (selector) => {
  const at = css.indexOf(`${selector} {`);
  assert.ok(at >= 0, `no rule for ${selector}`);
  return css.slice(at, css.indexOf('}', at));
};
const zIndex = (selector) => Number((rule(selector).match(/z-index:\s*(\d+)/) || [])[1]);

test('a row of actions with an open menu lies above the buttons beside the chat', () => {
  assert.ok(zIndex('.messageActions:has([role="menu"])') > zIndex('.exportFloating'));
});

test('the row of an answer is placed (static rows ignore z-index) only while its menu is open', () => {
  assert.match(rule('.messageWrapper:not(.user):not(.system) .messageActions:has([role="menu"])'), /position:\s*relative/);
  assert.match(rule('.messageWrapper:not(.user):not(.system) .messageActions'), /position:\s*static/);
});
