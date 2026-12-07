// Roadmap phase 1: when an updated engine does not start, StarkLLM goes back to the previous engine.
const test = require('node:test');
const assert = require('node:assert');
const Module = require('node:module');

const origLoad = Module._load;
Module._load = function (request, ...rest) {
  if (request === 'electron') return { app: { getVersion: () => '2.0.9', getPath: () => require('node:os').tmpdir() } };
  return origLoad.call(this, request, ...rest);
};
const { skipFailedUpdate, keepRollbackImages, rollbackEngine, otherCopy, engineContainers } = require('../engine');
Module._load = origLoad;

const DAY = 24 * 60 * 60 * 1000;

test('a failed update is not tried again for a day while the previous engine runs', () => {
  const state = { failedBuild: 'new', previousBuild: 'old', at: 1000 };
  assert.strictEqual(skipFailedUpdate(state, 'new', 'old', 1000 + DAY - 1), true);
  assert.strictEqual(skipFailedUpdate(state, 'new', 'old', 1000 + DAY + 1), false, 'tried again after a day');
  assert.strictEqual(skipFailedUpdate(state, 'newer', 'old', 2000), false, 'another new build is tried at once');
  assert.strictEqual(skipFailedUpdate(state, 'new', 'other', 2000), false, 'not when another engine runs');
  assert.strictEqual(skipFailedUpdate(null, 'new', 'old', 2000), false);
});

test('the running engine images are kept under a rollback tag', async () => {
  const calls = [];
  const runCmd = async (cmd, args) => {
    calls.push(args.join(' '));
    if (args[0] === 'inspect') return { code: 0, lines: [`sha256:${args[3]}`] };
    return { code: 0, lines: [] };
  };
  const previous = await keepRollbackImages('docker', 'old', { runCmd });
  assert.deepStrictEqual(previous, { backend: 'starkllm-backend:rollback', frontend: 'starkllm-frontend:rollback', build: 'old' });
  assert.ok(calls.includes('tag sha256:starkllm-backend starkllm-backend:rollback'));
  assert.ok(calls.includes('tag sha256:starkllm-frontend starkllm-frontend:rollback'));
});

test('no rollback when the running engine images cannot be found', async () => {
  const runCmd = async () => ({ code: 1, lines: ['Error: No such object'] });
  assert.strictEqual(await keepRollbackImages('docker', 'old', { runCmd }), null);
});

test('going back starts the kept images with their own build', async () => {
  let seen;
  const runCmd = async (cmd, args, opts) => {
    seen = { args, env: opts.env };
    return { code: 0, lines: [] };
  };
  const ok = await rollbackEngine({
    docker: 'docker', compose: 'c.yml', cwd: '/tmp', env: { SECRET_KEY: 'k', STARKLLM_ENGINE_BUILD: 'new' },
    previous: { backend: 'starkllm-backend:rollback', frontend: 'starkllm-frontend:rollback', build: 'old' },
    answers: async () => true, runCmd, wait: async (check) => check()
  });
  assert.strictEqual(ok, true);
  assert.deepStrictEqual(seen.args, ['compose', '-p', 'starkllm', '-f', 'c.yml', 'up', '-d', '--no-build']);
  assert.strictEqual(seen.env.STARKLLM_BACKEND_IMAGE, 'starkllm-backend:rollback');
  assert.strictEqual(seen.env.STARKLLM_FRONTEND_IMAGE, 'starkllm-frontend:rollback');
  assert.strictEqual(seen.env.STARKLLM_ENGINE_BUILD, 'old');
  assert.strictEqual(seen.env.SECRET_KEY, 'k', 'same data and key as the new engine');
});

test('going back fails when the previous engine does not answer either', async () => {
  const ok = await rollbackEngine({
    docker: 'docker', compose: 'c.yml', cwd: '/tmp', env: {},
    previous: { backend: 'b', frontend: 'f', build: 'old' },
    answers: async () => false, runCmd: async () => ({ code: 0, lines: [] }), wait: async (check) => check()
  });
  assert.strictEqual(ok, false);
});

test('an engine that does not prove itself after its start is stopped, and no other container', async () => {
  let waited = 0;
  const ran = [];
  const compose = require('node:path').resolve('c.yml');
  const runCmd = async (cmd, args) => {
    ran.push(args);
    if (args[0] === 'ps') return { code: 0, lines: [`aaaaaaaaaaaa\tn1\t${compose}`, 'bbbbbbbbbbbb\tstarkllm-backend\t/other/copy/docker-compose.yml', 'cccccccccccc\tn3\t', 'dddddddddddd', `eeeeeeeeeeee\tn5\t/x.yml,${compose}`] };
    return { code: 0, lines: [] };
  };
  const ok = await rollbackEngine({
    docker: 'docker', compose, cwd: '/tmp', env: {}, previous: { backend: 'b', frontend: 'f', build: 'old' }, timeoutMs: 60000,
    answers: async () => false, runCmd, wait: async (check, ms) => { waited = ms; return check(); }
  });
  assert.strictEqual(ok, false);
  assert.strictEqual(waited, 60000);
  assert.deepStrictEqual(ran[ran.length - 1], ['stop', 'aaaaaaaaaaaa', 'eeeeeeeeeeee']);
  assert.strictEqual(ran.filter((a) => a.includes('stop')).length, 1);
  // none of this file: nothing is stopped
  const none = [];
  await rollbackEngine({ docker: 'docker', compose, cwd: '/tmp', env: {}, previous: {}, answers: async () => false, wait: async () => false,
    runCmd: async (cmd, args) => { none.push(args[0]); return { code: 0, lines: args[0] === 'ps' ? ['bbbbbbbbbbbb\tn\t/other.yml'] : [] }; } });
  assert.deepStrictEqual(none, ['compose', 'ps']);
});

test('the compose file is recognised in other spellings; else the two fixed names; what was stopped is known', async () => {
  const fs = require('node:fs'); const path = require('node:path');
  const dir = fs.mkdtempSync(path.join(require('node:os').tmpdir(), 'starkllm,compose-'));
  const compose = path.join(dir, 'docker-compose.yml');
  fs.writeFileSync(compose, '');
  const go = async (rows, stopCode = 0) => {
    const ran = []; const previous = {};
    await rollbackEngine({ docker: 'docker', compose, cwd: dir, env: {}, previous, answers: async () => false, wait: async () => false,
      runCmd: async (cmd, args) => { ran.push(args); return { code: args[0] === 'stop' ? stopCode : 0, lines: args[0] === 'ps' ? rows : [] }; } });
    return [ran.filter((a) => a[0] === 'stop').map((a) => a.slice(1)), previous.stopped];
  };
  const id = 'aaaaaaaaaaaa';
  assert.deepStrictEqual(await go([`${id}\tn\t${compose}`]), [[[id]], true], 'a comma in the path');
  assert.deepStrictEqual(await go([`${id}\tn\t${dir}/x/../docker-compose.yml`]), [[[id]], true]);
  if (process.platform !== 'win32') {
    const link = `${dir}-link`;
    fs.symlinkSync(dir, link);
    assert.deepStrictEqual(await go([`${id}\tn\t${link}/docker-compose.yml`]), [[[id]], true]);
  }
  assert.deepStrictEqual(await go([`${id}\tstarkllm-backend\t/moved/away.yml`, 'bbbbbbbbbbbb\tother\t/moved/away.yml']), [[[id]], true], 'the fixed names');
  assert.deepStrictEqual(await go(['bbbbbbbbbbbb\tother\t/moved/away.yml']), [[], false]);
  assert.deepStrictEqual(await go([`${id}\tn\t${compose}`], 1), [[[id]], false], 'Docker refused');
});

test('changing to the engine without Docker stops the two containers of the engine only', () => {
  const ps = { code: 0, lines: ['aaaaaaaaaaaa\tstarkllm-backend', 'bbbbbbbbbbbb\tstarkllm-frontend', 'cccccccccccc\tmy-test', 'x\tstarkllm-backend', ''] };
  assert.deepStrictEqual(engineContainers(ps), ['aaaaaaaaaaaa', 'bbbbbbbbbbbb']);
  assert.deepStrictEqual(engineContainers({ code: 1, lines: ps.lines }), []);
});

test('containers of another copy have a text of their own, with the command that removes them', () => {
  assert.match(otherCopy(), /another copy of StarkLLM/);
  assert.match(otherCopy(), /docker rm -f starkllm-backend starkllm-frontend/);
});

test('a previous engine that proved itself and did not start is not called one that could not prove itself', () => {
  const src = require('node:fs').readFileSync(require('node:path').join(__dirname, '..', 'engine.js'), 'utf8').replace(/\r\n/g, '\n');
  const start = src.indexOf('const detailOfGoBack');
  const text = new Function('t', 'app', 'paths', `${src.slice(start, src.indexOf('\n  };', start) + 5)}\nreturn detailOfGoBack;`)((x) => x, { getVersion: () => '1' }, { log: 'l' });
  for (const proven of [true, false]) for (const stopped of [true, false]) {
    const d = text({ proven, stopped });
    assert.strictEqual(/could not prove/.test(d), !proven);
    assert.strictEqual(/did not start either/.test(d), proven);
    assert.strictEqual(/stopped again/.test(d), stopped);
    assert.strictEqual(/Nothing was stopped/.test(d), !stopped);
  }
  assert.match(src, /detail: detailOfGoBack\(previous\)/);
});
