// terminal-box.js with a fake spawn: off changes nothing; on, the Windows helper is opened once, each command goes
// through it with the internet only when asked for, and the task's end closes it and removes the temp folder.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { EventEmitter } = require('events');
const { boxFor, sweep, ON, RECORD } = require('../terminal-box');

function fakeSpawn(codes) {
  const calls = [];
  const spawn = (file, args, opts = {}) => {
    const child = new EventEmitter();
    child.stdout = new EventEmitter();
    child.stderr = new EventEmitter();
    const call = { file, args, input: null, env: opts.env };
    calls.push(call);
    child.stdin = { end: (b) => {
      call.input = b ? b.toString('utf8').split('\0') : null;
      const action = call.input ? call.input[2] : 'exec';
      setImmediate(() => { child.stdout.emit('data', Buffer.from(`did ${action}`)); child.emit('close', codes[action] ?? 0); });
    } };
    child.kill = () => {};
    return child;
  };
  return { spawn, calls };
}

// a PATH folder with the programs the Windows tests call as plain programs (npm as node with its own script), a tool
// folder in the home folder as StarkLLM gives them to the wall
function winTools(root) {
  const bin = path.join(root, 'bin');
  fs.mkdirSync(path.join(bin, 'node_modules', 'npm', 'bin'), { recursive: true });
  for (const f of ['node.exe', 'npm.cmd', 'sleep.exe', 'helper.exe', path.join('node_modules', 'npm', 'bin', 'npm-cli.js')]) fs.writeFileSync(path.join(bin, f), '');
  return { env: () => ({ Path: bin }), home: root, pathVar: bin };
}

test('off by default, and off means the plain runCommand', () => {
  assert.equal(ON, false);
  const runCommand = async () => ({ code: 0, output: '' });
  const b = boxFor({ folder: 'C:\\p', runCommand });
  assert.equal(b.run, runCommand);
  assert.equal(b.walled, null, 'off: the card says nothing');
  assert.equal(boxFor({ folder: 'C:\\p', runCommand, on: true }).walled, false, 'no wall on this computer: not walled off');
});

test('Windows: opened once, each command through the helper, closed at the end', async () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-boxt-'));
  const project = path.join(root, 'proj');
  fs.mkdirSync(project);
  const { spawn, calls } = fakeSpawn({});
  const b = boxFor({ folder: project, runCommand: null, on: true, runner: 'windows', helper: 'C:\\app\\starkllm-box.exe', tempRoot: root, spawn, fs, platform: 'win32', ...winTools(root) });
  assert.equal(b.walled, true);
  if (process.platform !== 'win32') return; // paths of the request are Windows paths
  const r1 = await b.run('npm test', { timeoutMs: 10000 });
  const r2 = await b.run('npm install x', { timeoutMs: 10000, network: true });
  assert.deepEqual(calls.map((c) => c.input[2]), ['open', 'run', 'run']);
  assert.deepEqual(calls.map((c) => c.input[6]), ['0', '0', '1'], 'internet only for the command the user said yes to');
  assert.ok(calls.every((c) => c.args.length === 0 && c.file === 'C:\\app\\starkllm-box.exe'));
  assert.equal(r1.output, 'did run');
  assert.equal(r2.code, 0);
  const temp = calls[0].input[5];
  assert.ok(fs.existsSync(temp));
  await b.close();
  assert.equal(calls.at(-1).input[2], 'close');
  assert.ok(!fs.existsSync(temp), 'the temp folder is removed');
  fs.rmSync(root, { recursive: true, force: true });
});

test('Windows: only a plain program call runs walled off, online or not; anything else as without the wall', async () => {
  if (process.platform !== 'win32') return; // paths of the request are Windows paths
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-boxt-'));
  const project = path.join(root, 'proj');
  const bin = path.join(root, 'bin');
  fs.mkdirSync(project);
  fs.mkdirSync(bin);
  fs.writeFileSync(path.join(bin, 'git.exe'), '');
  const { spawn, calls } = fakeSpawn({});
  const tools = { env: () => ({ Path: bin }), home: root, pathVar: bin };
  const b = boxFor({ folder: project, on: true, runner: 'windows', helper: 'C:\\b.exe', tempRoot: root, spawn, fs, platform: 'win32', ...tools });
  const outside = [];
  const b2 = boxFor({ folder: project, on: true, runner: 'windows', helper: 'C:\\b.exe', tempRoot: root, spawn, fs, platform: 'win32', ...tools,
    runCommand: async (command, opts) => { outside.push([command, opts.walled]); return { code: 0, output: 'as before', timedOut: false }; } });
  await b.run('git fetch origin', { timeoutMs: 10000, network: true });
  await b.run('git status', { timeoutMs: 10000 });
  const [online, offline] = calls.slice(1).map((c) => c.input);
  const before = calls.length;
  // anything else is not walled off: it runs as without the wall, and says so (walledFor)
  assert.equal(b2.walledFor('git status'), true);
  assert.equal(b2.walledFor('git status; git log'), false);
  // a program outside the Windows folder, the project and the tool folders (Program Files): not walled off
  const pf = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-boxpf-'));
  fs.writeFileSync(path.join(pf, 'tool.exe'), '');
  const b3 = boxFor({ folder: project, on: true, runner: 'windows', helper: 'C:\\b.exe', tempRoot: root, spawn, fs, platform: 'win32', home: root,
    pathVar: `${bin};${pf}`, env: () => ({ Path: `${bin};${pf}` }) });
  assert.equal(b3.walledFor('tool x'), false);
  assert.equal(b3.walledFor('git status'), true);
  fs.rmSync(pf, { recursive: true, force: true });
  assert.equal((await b2.run('git status; git log', { timeoutMs: 10000, walled: false })).output, 'as before');
  assert.deepEqual(outside, [['git status; git log', false]]);
  // shown inside the wall but not a plain call any more: it does not start at all
  const r = await b2.run('git status; git log', { timeoutMs: 10000, walled: true });
  assert.equal(r.code, 125);
  assert.equal(outside.length, 1, 'never run outside the wall');
  assert.equal(calls.length, before, 'and not through the helper either');
  assert.equal(online.at(-5), '3', 'the program and two words');
  assert.equal(online.at(-4).toLowerCase(), path.join(bin, 'git.exe').toLowerCase());
  assert.deepEqual(online.slice(-3, -1), ['fetch', 'origin']);
  assert.equal(online[6], '1', 'the internet only for the command the user said yes to');
  assert.equal(offline.at(-3).toLowerCase(), path.join(bin, 'git.exe').toLowerCase(), 'offline the same');
  assert.equal(offline[6], '0');
  await b.close();
  await b2.close();
  fs.rmSync(root, { recursive: true, force: true });
});

test('Windows: when the wall cannot be set up, nothing is run', async () => {
  if (process.platform !== 'win32') return;
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-boxt-'));
  const project = path.join(root, 'proj');
  fs.mkdirSync(project);
  const { spawn, calls } = fakeSpawn({ open: 125 });
  const b = boxFor({ folder: project, on: true, runner: 'windows', helper: 'C:\\b.exe', tempRoot: root, spawn, fs, platform: 'win32', ...winTools(root) });
  const r = await b.run('npm test', { timeoutMs: 10000 });
  assert.equal(r.code, 125);
  assert.equal(r.note, 'box', 'the card shows the line translated');
  assert.match(r.noteText, /Nothing was run/, 'the assistant reads it in English');
  assert.deepEqual(calls.map((c) => c.input[2]), ['open', 'close'], 'a failed open is undone at once');
  const t = await b.run('helper timed out', { timeoutMs: 10000 });
  assert.equal(t.code, 125, 'tries to open again, still runs nothing');
  assert.deepEqual(calls.map((c) => c.input[2]), ['open', 'close', 'open', 'close']);
  assert.ok(!calls.some((c) => c.input[2] === 'run'));
  fs.rmSync(root, { recursive: true, force: true });
});

test('Windows: a command stopped after its time is marked as such', async () => {
  if (process.platform !== 'win32') return;
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-boxt-'));
  const project = path.join(root, 'proj');
  fs.mkdirSync(project);
  const { spawn } = fakeSpawn({ run: 124 });
  const b = boxFor({ folder: project, on: true, runner: 'windows', helper: 'C:\\b.exe', tempRoot: root, spawn, fs, platform: 'win32', ...winTools(root) });
  const r = await b.run('sleep', { timeoutMs: 1000 });
  assert.equal(r.timedOut, true);
  assert.equal(r.note, 'timeout');
  assert.match(r.noteText, /ran too long/);
  assert.doesNotMatch(r.output, /ran too long/, 'the line is not in the output twice');
  await b.close();
  fs.rmSync(root, { recursive: true, force: true });
});

test('Linux: bubblewrap with the network only when asked for', async () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-boxt-'));
  const { spawn, calls } = fakeSpawn({});
  const b = boxFor({ folder: '/home/u/proj', on: true, runner: 'linux', bwrap: '/usr/bin/bwrap', tempRoot: '/tmp', spawn, fs: { mkdirSync() {}, rmSync() {} }, platform: 'linux', env: () => ({ GIT_PAGER: 'cat', OPENAI_API_KEY: 'x', PATH: '/usr/bin' }) });
  await b.run('make', { timeoutMs: 1000 });
  await b.run('curl x', { timeoutMs: 1000, network: true });
  assert.equal(calls[0].file, '/usr/bin/bwrap');
  assert.equal(calls[0].env.GIT_PAGER, 'cat', 'the terminal\'s own environment (commandEnv) reaches the command');
  assert.ok(!('OPENAI_API_KEY' in calls[0].env), 'only the listed variables');
  assert.ok(!calls[0].args.includes('--share-net') && calls[1].args.includes('--share-net'));
  assert.deepEqual(calls[0].args.slice(-3), ['bash', '-c', 'make']);
  await b.close();
  fs.rmSync(root, { recursive: true, force: true });
  const home = boxFor({ folder: '/home/u', on: true, runner: 'linux', bwrap: '/usr/bin/bwrap', tempRoot: '/tmp', home: '/home/u', spawn, fs: { mkdirSync() {}, rmSync() {} }, platform: 'linux' });
  const r = await home.run('ls', { timeoutMs: 1000 });
  assert.equal(r.code, 125, 'the home folder itself is never walled in: nothing runs');
  assert.equal(calls.length, 2);
});

test('the record of open walls: written at open, emptied at close, swept at the next start', async () => {
  if (process.platform !== 'win32') return;
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-boxt-'));
  const project = path.join(root, 'proj');
  const data = path.join(root, 'data');
  fs.mkdirSync(project);
  fs.mkdirSync(data);
  const file = path.join(data, RECORD);
  const { spawn, calls } = fakeSpawn({});
  const tools = winTools(root);
  const b = boxFor({ folder: project, on: true, runner: 'windows', helper: 'C:\\b.exe', tempRoot: root, dir: data, spawn, fs, platform: 'win32', ...tools });
  await b.run('npm test', { timeoutMs: 10000 });
  const rec = JSON.parse(fs.readFileSync(file, 'utf8'));
  assert.equal(rec.length, 1);
  assert.equal(rec[0].folder, fs.realpathSync.native(project), 'the real path goes to the helper');
  // the app ends here without closing (a crash); the next start closes the wall and deletes its temp folder
  assert.ok(fs.existsSync(rec[0].temp));
  const before = calls.length;
  const nothing = await sweep({ dir: data, tempRoot: root, fs, spawn });
  assert.deepEqual(nothing, { closed: 0, left: 1 }, 'without the helper the wall stays in the record');
  assert.equal(calls.length, before);
  const r = await sweep({ dir: data, tempRoot: root, fs, spawn, helper: 'C:\\b.exe' });
  assert.deepEqual(r, { closed: 1, left: 0 });
  assert.deepEqual(calls.at(-1).input.slice(2, 5), ['close', rec[0].task, rec[0].folder]);
  assert.ok(!fs.existsSync(rec[0].temp) && !fs.existsSync(file));
  // a normal end leaves no record
  const b2 = boxFor({ folder: project, on: true, runner: 'windows', helper: 'C:\\b.exe', tempRoot: root, dir: data, spawn, fs, platform: 'win32', ...tools });
  await b2.run('npm test', { timeoutMs: 10000 });
  await b2.close();
  assert.ok(!fs.existsSync(file));
  fs.rmSync(root, { recursive: true, force: true });
});

test('the sweep also finds the temp folder when TEMP is given in its short form (C:\\Users\\RUNNER~1)', async () => {
  if (process.platform !== 'win32') return;
  const long = 'C:\\Users\\runneradmin\\AppData\\Local\\Temp';
  const short = 'C:\\Users\\RUNNER~1\\AppData\\Local\\Temp';
  const temp = `${long}\\starkllm-box-Tabc123`;
  const removed = [];
  const stub = {
    readFileSync: () => JSON.stringify([{ runner: 'linux', task: 'Tabc123', folder: 'C:\\p', temp }]),
    writeFileSync() {},
    rmSync: (p) => removed.push(p),
    realpathSync: Object.assign((p) => p, { native: (p) => (p === short ? long : p) }),
  };
  const r = await sweep({ dir: 'C:\\data', tempRoot: short, fs: stub, spawn: () => { throw new Error('nothing runs'); } });
  assert.deepEqual(r, { closed: 1, left: 0 });
  assert.ok(removed.includes(temp), 'the temp folder made under the real path is deleted');
  // and still only ours: the same name under another folder stays
  removed.length = 0;
  stub.readFileSync = () => JSON.stringify([{ runner: 'linux', task: 'Tabc123', folder: 'C:\\p', temp: 'C:\\Other\\starkllm-box-Tabc123' }]);
  await sweep({ dir: 'C:\\data', tempRoot: short, fs: stub, spawn: () => { throw new Error('nothing runs'); } });
  assert.ok(!removed.includes('C:\\Other\\starkllm-box-Tabc123'));
});

test('the sweep deletes only temp folders of ours and drops records that are not ours', async () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-boxt-'));
  const keep = path.join(root, 'keep-me');
  const other = path.join(os.tmpdir(), 'elsewhere', 'starkllm-box-Tabc');
  fs.mkdirSync(keep);
  fs.writeFileSync(path.join(root, RECORD), JSON.stringify([{ runner: 'linux', temp: keep }, { runner: 'linux', temp: other }, { runner: 'windows', task: '../x', folder: 'C:\\p', temp: 'C:\\t' }]));
  const { spawn, calls } = fakeSpawn({});
  const r = await sweep({ dir: root, tempRoot: root, fs, spawn, helper: 'C:\\b.exe' });
  assert.equal(r.left, 0);
  assert.ok(fs.existsSync(keep), 'a folder not named as ours stays');
  assert.equal(calls.length, 0, 'a record that is not a request of ours starts nothing');
  assert.deepEqual(await sweep({ dir: path.join(root, 'none'), tempRoot: root, fs, spawn }), { closed: 0, left: 0 });
  fs.rmSync(root, { recursive: true, force: true });
});

test('the card is told when a command is not walled off (and nothing while the switch is off)', async () => {
  const { createTerminal } = require('../terminal-core');
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-boxt-'));
  const asked = [];
  const ask = async (q) => { asked.push(q); return { ok: true }; };
  const run = async () => ({ code: 0, output: '' });
  const off = await createTerminal({ root, fs, run }).call('run_command', { command: 'npm test' }, { ask });
  const no = await createTerminal({ root, fs, run, walled: false }).call('run_command', { command: 'npm test' }, { ask });
  const yes = await createTerminal({ root, fs, run, walled: true }).call('run_command', { command: 'npm test' }, { ask });
  assert.ok(!('walled' in asked[0].extra) && !('walled' in off.step.extra));
  assert.equal(asked[1].extra.walled, false);
  assert.equal(no.step.extra.walled, false);
  assert.equal(asked[2].extra.walled, true);
  assert.equal(yes.step.extra.walled, true);
  assert.equal(yes.step.extra.network, false, 'with the wall mark, whether the internet was open');
  assert.ok(!('network' in off.step.extra));
  assert.equal(asked[2].native.walled, true, 'the window of its own shows the mark too');
  assert.ok(!('walled' in asked[0].native));
  fs.rmSync(root, { recursive: true, force: true });
});

test('a line of the wall goes to the card as a key and to the assistant in English', async () => {
  const { createTerminal } = require('../terminal-core');
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-boxt-'));
  const run = async () => ({ code: 125, output: '', note: 'box', noteText: 'The command did not start: the wall around it could not be set up. Nothing was run.', timedOut: false });
  const r = await createTerminal({ root, fs, run, walled: true }).call('run_command', { command: 'npm test' }, { ask: async () => ({ ok: true }) });
  assert.equal(r.step.extra.note, 'box');
  assert.equal(r.step.extra.output, '', 'the card shows the translated line, not the English one');
  assert.match(r.output, /Nothing was run/);
  const odd = await createTerminal({ root, fs, run: async () => ({ code: 1, output: 'x', note: 'other' }), walled: true }).call('run_command', { command: 'npm test' }, { ask: async () => ({ ok: true }) });
  assert.ok(!('note' in odd.step.extra), 'only the two known lines');
  fs.rmSync(root, { recursive: true, force: true });
});
