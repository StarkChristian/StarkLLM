// Which commands run without the user's yes.
const test = require('node:test');
const assert = require('node:assert/strict');
const { classifyCommand } = require('../terminal-core');

test('only git --version runs by itself; tools that read settings of the project ask', () => {
  const o = { root: '/home/u/proj', platform: 'linux' };
  assert.equal(classifyCommand('git --version', o).readOnly, true);
  for (const c of ['git status', 'git diff', 'git diff a.txt', 'git log', 'git log --oneline -5', 'git show', 'git branch', 'git branch -a', 'git remote -v', 'GIT STATUS',
    'npm -v', 'npm --version', 'dotnet --version']) {
    const k = classifyCommand(c, o);
    assert.equal(k.blocked, false, c);
    assert.equal(k.readOnly, false, c);
  }
});
