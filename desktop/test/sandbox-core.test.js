// sandbox-core.js: the request for the Windows helper, the macOS profile, the Linux arguments, the folders that may
// never be opened, and which runner a computer has. Nothing is started here.
const test = require('node:test');
const assert = require('node:assert/strict');
const box = require('../sandbox-core');

const W = { task: 'T1', folder: 'C:\\proj', temp: 'C:\\proj-tmp\\box', cmd: 'C:\\Windows\\System32\\cmd.exe' };

test('the Windows request: fields by NUL, lists with their length, limits checked', () => {
  const b = box.encodeRequest({ ...W, args: ['/d', '/c', 'npm test'], network: true, read: ['C:\\Users\\u\\.nvm'] });
  const f = b.toString('utf8').split('\0');
  assert.deepEqual(f, ['starkllm-box', '1', 'run', 'T1', 'C:\\proj', 'C:\\proj-tmp\\box', '1', '600', '4096', '64', '1', 'C:\\Users\\u\\.nvm', '4', 'C:\\Windows\\System32\\cmd.exe', '/d', '/c', 'npm test', '']);
  assert.equal(box.encodeRequest(W).toString('utf8').split('\0')[6], '0', 'no internet unless asked for');
  assert.deepEqual(box.encodeRequest({ ...W, action: 'close', args: ['x'] }).toString('utf8').split('\0').slice(2, 4), ['close', 'T1']);
  assert.throws(() => box.encodeRequest({ ...W, action: 'grant' }), /bad action/);
  assert.throws(() => box.encodeRequest({ ...W, task: 'a/b' }), /task must be/);
  for (const x of [{ folder: 'proj' }, { folder: 'C:\\a\0b' }, { temp: 'C:\\t\nx' }, { cmd: '' }, { args: ['a\0b'] }, { read: ['relative'] },
    { seconds: 0 }, { seconds: 99999 }, { memoryMB: 10 }, { processes: 5000 }, { read: Array(40).fill('C:\\x') }, { network: 'true' }]) {
    if (x.network !== undefined) { assert.equal(box.encodeRequest({ ...W, ...x }).toString('utf8').split('\0')[6], '0', 'only true opens the internet'); continue; }
    assert.throws(() => box.encodeRequest({ ...W, ...x }), /must be|bad|out of range/, JSON.stringify(x));
  }
});

test('folders the wall never opens for writing', () => {
  const win = { platform: 'win32', home: 'C:\\Users\\u' };
  for (const f of ['C:\\', 'C:', 'D:\\', 'C:\\Windows', 'C:\\Windows\\System32', 'C:\\Program Files\\x', 'C:\\Users', 'C:\\Users\\u', 'c:\\users\\U\\', 'C:\\ProgramData\\y', 'rel']) {
    assert.notEqual(box.unsafeFolder(f, win), '', f);
  }
  for (const f of ['C:\\Users\\u\\code\\proj', 'D:\\work\\site', 'C:\\proj']) assert.equal(box.unsafeFolder(f, win), '', f);
  const mac = { platform: 'darwin', home: '/Users/u' };
  for (const f of ['/', '/Users/u', '/usr/local', '/System/x', '/Users', '/etc']) assert.notEqual(box.unsafeFolder(f, mac), '', f);
  assert.equal(box.unsafeFolder('/Users/u/code/p', mac), '');
  assert.throws(() => box.spawnSpec({ runner: 'windows', command: 'dir', project: 'C:\\Users\\u', temp: 'C:\\t', helper: 'C:\\b.exe', home: 'C:\\Users\\u' }), /cannot be walled off/);
});

test('the macOS profile: deny by default, only the folders named, internet only when asked, paths quoted', () => {
  const p = box.macProfile({ project: '/Users/u/p "x"', temp: '/private/tmp/b', read: ['/Users/u/.nvm'] });
  assert.match(p, /^\(version 1\)\n\(deny default\)/);
  assert.ok(p.includes('(allow file-read* file-write* (subpath "/Users/u/p \\"x\\"") (subpath "/private/tmp/b"))'));
  assert.ok(p.includes('(allow file-read* (subpath "/Users/u/.nvm"))'));
  assert.ok(!/network/.test(p), 'no internet');
  assert.match(box.macProfile({ project: '/p', temp: '/t', network: true }), /network-outbound/);
  assert.throws(() => box.macProfile({ project: '/p\n(allow default)', temp: '/t' }), /bad path/);
  assert.ok(!/\(allow default\)/.test(p));
  assert.ok(p.includes('(allow signal (target same-sandbox))') && !/\(allow [^)]*\bsignal\)/.test(p), 'signals only inside the sandbox');
  assert.ok(!p.includes('(allow file-read-metadata)'), 'no metadata of the whole disk');
  assert.ok(p.includes('(literal "/Users/u")') && p.includes('(literal "/Users")'), 'the folders above the project can be seen');
  assert.ok(!p.includes('(subpath "/Users/u")'), 'not what the home folder holds');
});

test('the Linux arguments: everything unshared, the network only when asked, the project bound', () => {
  const a = box.linuxArgs({ project: '/home/u/p', temp: '/tmp/b' });
  assert.ok(a.includes('--unshare-all') && !a.includes('--share-net') && a.includes('--die-with-parent'));
  assert.deepEqual(a.slice(a.indexOf('--bind', a.indexOf('/tmp/b') - 2), a.indexOf('--chdir')), ['--bind', '/tmp/b', '/tmp/b', '--bind', '/home/u/p', '/home/u/p']);
  assert.ok(box.linuxArgs({ project: '/home/u/p', temp: '/tmp/b', network: true }).includes('--share-net'));
  const t = box.linuxArgs({ project: '/home/u/p', temp: '/tmp/b', read: ['/home/u/.nvm', 'relative'] });
  assert.equal(t.join(' ').includes('--ro-bind-try /home/u/.nvm /home/u/.nvm'), true, 'tool folders read only');
  assert.ok(!t.includes('relative'));
  assert.deepEqual(t.slice(t.indexOf('HOME') - 1, t.indexOf('HOME') + 2), ['--setenv', 'HOME', '/tmp/b']);
});

test('tool folders: only those in the home folder, not the project, at most 32', () => {
  const win = box.toolFolders('C:\\Windows\\system32;C:\\Users\\u\\AppData\\Roaming\\nvm;"C:\\Users\\u\\.cargo\\bin";C:\\Users\\u\\code\\p\\node_modules\\.bin;c:\\users\\u\\appdata\\roaming\\NVM;rel',
    { home: 'C:\\Users\\u', platform: 'win32', project: 'C:\\Users\\u\\code\\p' });
  assert.deepEqual(win, ['C:\\Users\\u\\AppData\\Roaming\\nvm', 'C:\\Users\\u\\.cargo\\bin']);
  assert.deepEqual(box.toolFolders('/usr/bin:/home/u/.local/bin:/home/u2/x', { home: '/home/u', platform: 'linux' }), ['/home/u/.local/bin']);
  assert.equal(box.toolFolders(Array.from({ length: 50 }, (_, i) => `/home/u/t${i}`).join(':'), { home: '/home/u', platform: 'linux' }).length, 32);
});

test('which runner, and how a command starts inside it', () => {
  assert.equal(box.runnerOf({ platform: 'win32', helper: 'C:\\x\\starkllm-box.exe' }), 'windows');
  assert.equal(box.runnerOf({ platform: 'win32' }), '');
  assert.equal(box.runnerOf({ platform: 'darwin', sandboxExec: '/usr/bin/sandbox-exec' }), 'mac');
  assert.equal(box.runnerOf({ platform: 'linux' }), '');
  const npm = { cmd: 'C:\\node\\node.exe', args: ['C:\\node\\node_modules\\npm\\bin\\npm-cli.js', 'test'] };
  const w = box.spawnSpec({ runner: 'windows', task: 'T1', command: 'npm test', project: 'C:\\code\\p', temp: 'C:\\t\\b', helper: 'C:\\app\\starkllm-box.exe', network: false, direct: npm });
  assert.equal(w.file, 'C:\\app\\starkllm-box.exe');
  assert.deepEqual(w.args, [], 'the command never reaches the helper\'s own command line');
  const f = w.input.toString('utf8').split('\0');
  assert.equal(f[6], '0');
  assert.deepEqual(f.slice(-5, -1), ['3', 'C:\\node\\node.exe', 'C:\\node\\node_modules\\npm\\bin\\npm-cli.js', 'test'], 'the program itself, no PowerShell');
  const m = box.spawnSpec({ runner: 'mac', command: 'make', project: '/Users/u/p', temp: '/private/tmp/b', home: '/Users/u' });
  assert.deepEqual([m.file, m.args[0], m.args.slice(2)], ['/usr/bin/sandbox-exec', '-p', ['/usr/bin/env', 'HOME=/private/tmp/b', 'TMPDIR=/private/tmp/b', '/bin/bash', '-c', 'make']]);
  assert.equal(box.spawnSpec({ runner: '', command: 'x', project: '/p/q', temp: '/t' }), null);
  assert.equal(box.exitNote(125, 'windows'), 'The command did not start: the wall around it could not be set up. Nothing was run.');
  assert.equal(box.exitNote(1, 'windows'), '');
});

test('Windows: a plain program call starts directly, everything else in PowerShell', () => {
  const files = new Set(['C:\\Git\\cmd\\git.exe', 'C:\\node\\npm.cmd', 'C:\\node\\npm.ps1', 'C:\\node\\node.exe', 'C:\\node\\node_modules\\npm\\bin\\npm-cli.js',
    'C:\\py\\pip.exe', 'C:\\tools\\yarn.cmd', 'C:\\Windows\\System32\\curl.exe', 'C:\\first\\pip.ps1']);
  const o = { pathVar: 'C:\\Git\\cmd;"C:\\node";relative;C:\\py;C:\\tools;C:\\Windows\\System32', exists: (f) => files.has(f) };
  assert.deepEqual(box.directCall('git clone https://github.com/a/b.git', o), { cmd: 'C:\\Git\\cmd\\git.exe', args: ['clone', 'https://github.com/a/b.git'] });
  assert.deepEqual(box.directCall('git.exe  fetch origin', o), { cmd: 'C:\\Git\\cmd\\git.exe', args: ['fetch', 'origin'] });
  assert.deepEqual(box.directCall('npm install @types/node lodash@^4.17', o), { cmd: 'C:\\node\\node.exe', args: ['C:\\node\\node_modules\\npm\\bin\\npm-cli.js', 'install', '@types/node', 'lodash@^4.17'] });
  assert.deepEqual(box.directCall('pip install -r requirements.txt', o), { cmd: 'C:\\py\\pip.exe', args: ['install', '-r', 'requirements.txt'] });
  assert.equal(box.directCall('pip install x', { ...o, pathVar: `C:\\first;${o.pathVar}` }), null, 'a script of that name comes first in PowerShell');
  for (const c of ['yarn add x', 'curl https://x.example', 'npm install x; git push', 'git clone "https://x/y"', 'git push $remote', 'npm install x | more',
    'git clone `x', 'npm ci > out.txt', 'npx -y x,y', 'git fetch #x', '& git fetch', '.\\git.exe fetch', 'C:\\Git\\cmd\\git.exe fetch', 'git.cmd fetch', 'nothing here', '']) {
    assert.equal(box.directCall(c, o), null, c);
  }
  const spec = (network, direct) => box.spawnSpec({ runner: 'windows', task: 'T1', command: 'git fetch', project: 'C:\\code\\p', temp: 'C:\\t\\b', helper: 'C:\\b.exe', network, direct });
  const d = { cmd: 'C:\\Git\\cmd\\git.exe', args: ['fetch'] };
  const f = spec(true, d).input.toString('utf8').split('\0');
  assert.deepEqual(f.slice(-4, -1), ['2', 'C:\\Git\\cmd\\git.exe', 'fetch'], 'the program itself, no PowerShell');
  assert.deepEqual(spec(false, d).input.toString('utf8').split('\0').slice(-4, -1), ['2', 'C:\\Git\\cmd\\git.exe', 'fetch'], 'offline as well');
  assert.throws(() => spec(true, null), /only a plain program call/, 'a PowerShell never goes into the wall');
});

test('Windows: walled off only a program the restricted container can start', () => {
  const o = { systemRoot: 'C:\\Windows', folders: ['C:\\code\\p', 'C:\\Users\\u\\.nvm\\v20'] };
  const at = (cmd, args = []) => box.startsInside({ cmd, args }, o);
  assert.equal(at('C:\\Windows\\System32\\cmd.exe'), true);
  assert.equal(at('C:\\code\\p\\tools\\x.exe'), true);
  assert.equal(at('C:\\Users\\u\\.nvm\\v20\\node.exe', ['C:\\Users\\u\\.nvm\\v20\\node_modules\\npm\\bin\\npm-cli.js', 'test']), true);
  assert.equal(at('C:\\Program Files\\Git\\cmd\\git.exe'), false, 'Program Files: outside the wall');
  assert.equal(at('C:\\Program Files\\nodejs\\node.exe', ['C:\\Program Files\\nodejs\\node_modules\\npm\\bin\\npm-cli.js']), false);
  assert.equal(at('C:\\code\\p2\\x.exe'), false, 'a folder that only starts like the project');
  assert.equal(at('C:\\Windows2\\x.exe'), false);
  assert.equal(box.startsInside({ cmd: 'C:\\code\\p\\x.exe', args: [] }, { ...o, real: () => 'C:\\Program Files\\x.exe' }), false, 'a link to elsewhere counts as elsewhere');
  assert.equal(box.startsInside({ cmd: 'C:\\code\\p\\x.exe', args: [] }, { ...o, real: () => '' }), false, 'no real path: not walled off');
  assert.equal(box.startsInside(null, o), false);
});

test('the terminal tells the runner whether the command may use the internet (asked as such on the card)', async () => {
  const fs = require('fs');
  const os = require('os');
  const path = require('path');
  const { createTerminal } = require('../terminal-core');
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-box-'));
  const seen = [];
  const t = createTerminal({ root, fs, run: async (command, o) => { seen.push([command, o.network]); return { code: 0, output: '' }; } });
  const asked = [];
  const ask = async (q) => { asked.push(q); return { ok: true }; };
  await t.call('run_command', { command: 'npm test' }, { ask });
  await t.call('run_command', { command: 'npm install left-pad' }, { ask });
  assert.deepEqual(seen, [['npm test', false], ['npm install left-pad', true]]);
  assert.equal(asked[1].extra.network, true, 'the card said it uses the internet');
});

test('the environment of a walled command: only what programs need', () => {
  const out = box.minimalEnv({ Path: 'C:\\Windows', SystemRoot: 'C:\\Windows', GIT_PAGER: 'cat', GIT_CONFIG_COUNT: '1', LC_ALL: 'C', CI: '1', https_proxy: 'http://127.0.0.1:9',
    GITHUB_TOKEN: 'x', USERPROFILE: 'C:\\Users\\u', APPDATA: 'a', SSH_AUTH_SOCK: 's', NODE_OPTIONS: '--require x', ELECTRON_RUN_AS_NODE: '1', HOME: '/home/u' });
  assert.deepEqual(Object.keys(out).sort(), ['CI', 'GIT_CONFIG_COUNT', 'GIT_PAGER', 'LC_ALL', 'Path', 'SystemRoot', 'https_proxy']);
});
