// Test builds are named "-beta.N" (owner, 8 Dec 2026): a "2.8.0-rc4" build could not update itself to 2.8.0.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const { versionProblem } = require('../build/check-version');

test('a final version or -beta.N is built; -rcN and other labels are not', () => {
  assert.equal(versionProblem('2.8.1'), null);
  assert.equal(versionProblem('2.8.1-beta.1'), null);
  assert.equal(versionProblem('2.10.0-beta.12'), null);
  assert.match(versionProblem('2.8.0-rc4'), /2\.8\.0-beta\.N/);
  assert.match(versionProblem('2.8.0-rc.1'), /not "-rc\.1"/);
  assert.match(versionProblem('2.8.1-beta'), /-beta\.N/, 'the number is part of the label');
  assert.ok(versionProblem('v2.8.1'));
  assert.ok(versionProblem(''));
});

test('the version in package.json follows the rule, and every build script checks it', () => {
  const pkg = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'package.json'), 'utf8'));
  assert.equal(versionProblem(pkg.version), null, pkg.version);
  assert.match(pkg.scripts.predist, /node build\/check-version\.js/);
  assert.match(pkg.scripts['dist:test'], /node build\/check-version\.js/);
});
