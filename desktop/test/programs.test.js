// Programs are started with their full path; the current folder is never a place to look for them.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const { system32, findProgram, pathFolders, withoutFolderInPath } = require('../programs');

const DESKTOP = path.join(__dirname, '..');
const code = (f) => fs.readFileSync(path.join(DESKTOP, f), 'utf8').replace(/\r\n/g, '\n');

test('programs of Windows are named with their full path', () => {
  const env = { SystemRoot: 'D:\\Windows' };
  assert.equal(system32('taskkill', env), 'D:\\Windows\\System32\\taskkill.exe');
  assert.equal(system32('tar.exe', env), 'D:\\Windows\\System32\\tar.exe');
  assert.equal(system32('powershell', env), 'D:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe');
  // a variable that is not a full path is not used
  assert.equal(system32('reg', { SystemRoot: '.' }), 'C:\\Windows\\System32\\reg.exe');
  assert.equal(system32('reg', {}), 'C:\\Windows\\System32\\reg.exe');
});

test('docker and nvidia-smi come from the folders of PATH, never from the current folder', () => {
  const files = new Set(['C:\\proj\\docker.exe', 'docker.exe', 'C:\\Docker\\docker.exe']);
  const exists = (f) => files.has(f);
  const find = (PATH) => findProgram('docker', { env: { Path: PATH }, platform: 'win32', exists });
  assert.equal(find('.;;bin;"C:\\Docker";C:\\x'), 'C:\\Docker\\docker.exe');
  assert.equal(find('.;;'), null);
  assert.equal(findProgram('docker', { env: {}, platform: 'linux' }), 'docker');
  assert.deepEqual(pathFolders('/usr/bin::.:bin:/opt', 'linux'), ['/usr/bin', '/opt']);
});

test("the terminal's PATH has no relative folders and nothing of the project", () => {
  const env = { Path: 'C:\\Windows\\System32;.;;node_modules\\.bin;C:\\Proj\\tools;c:\\proj;C:\\Project2', X: '1' };
  assert.deepEqual(withoutFolderInPath(env, 'C:\\proj', 'win32'), { Path: 'C:\\Windows\\System32;C:\\Project2', X: '1' });
  assert.equal(withoutFolderInPath({ PATH: '/usr/bin:/p/a/bin:.:/p/ab' }, '/p/a', 'linux').PATH, '/usr/bin:/p/ab');
  const term = code('terminal-core.js');
  assert.match(term, /withoutFolderInPath\(out, folder, platform\)/);
  assert.match(term, /out\.NoDefaultCurrentDirectoryInExePath = '1'/);
  const web = code('webtask.js');
  assert.ok(!/commandEnv\(\)/.test(web));
  assert.match(web, /commandEnv\(cwd, \{ offline: getShared\(\)\.isOffline\(\) \}\)/);
});

test('the main process turns off the current folder first of all, then leaves the folder it was started from', () => {
  const main = code('main.js');
  assert.match(main.split('\n')[0], /^process\.env\.NoDefaultCurrentDirectoryInExePath = '1';/);
  assert.ok(main.indexOf('process.chdir(') > 0 && main.indexOf('process.chdir(') < main.indexOf('app.whenReady()'));
});

test('no program of Windows is started by its bare name', () => {
  const bad = [];
  for (const f of fs.readdirSync(DESKTOP).filter((x) => x.endsWith('.js'))) {
    const re = /\b(?:spawn|spawnFn|spawnSync|spawnImpl|execFile|execFileSync|execSync|run|runCmd)\(\s*(['"`])((?:powershell|pwsh|cmd|reg|taskkill|tar|nvidia-smi|docker|wmic|netsh|where|curl)(?:\.exe)?)\1/g;
    for (const m of code(f).matchAll(re)) bad.push(`${f}: ${m[0]}`);
  }
  assert.deepEqual(bad, []);
  // the command shell of .cmd launchers too
  assert.ok(!/shell: true/.test(code('mcp-client.js')));
});
