// Roadmap phase 2: StarkLLM without Docker Desktop. The engine package is downloaded, checked, unpacked and started.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');
const { START_MARKER, lastRun, blockedFile, packageName, packageUrl, engineMode, readEngineChoice, writeEngineChoice, bundledPackage, removeDownloadedPackages, parseSha256, ensurePackage, nativeEnv, unsupportedMac, pythonPath, pythonArgs, engineBase, stopGroup, askToStop, startNative, sitePackages, missingParts, waitForPackage, missingModule } = require('../native-engine');
const { createGuard } = require('../netguard');

const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'native-engine-'));
const sha = (text) => crypto.createHash('sha256').update(text).digest('hex');

// stand-ins: "download" writes a known zip text (or the checksum file), "unzip" lays out a package
function fakeDeps({ zipText = 'zip-bytes', shaText, unzipOk = true, hop = null } = {}) {
  const calls = [];
  return {
    calls,
    deps: {
      tmpdir: os.tmpdir,
      download: async (url, target, onProgress = () => {}, redirects = 5, onHop = () => {}) => {
        calls.push(url);
        if (hop) onHop(hop);
        fs.writeFileSync(target, url.endsWith('.sha256') ? (shaText ?? `${sha(zipText)}  pkg.zip\n`) : zipText);
        onProgress(zipText.length, zipText.length);
      },
      unzip: async (zip, dir) => {
        if (!unzipOk) return;
        fs.mkdirSync(path.dirname(pythonPath(dir)), { recursive: true });
        fs.writeFileSync(pythonPath(dir), '');
        fs.writeFileSync(path.join(dir, 'engine.json'), '{"version":"2.1.0"}');
      }
    }
  };
}

test('package name and URL follow the release', () => {
  assert.strictEqual(packageName('2.1.0', 'win32'), 'StarkLLM-engine-v2.1.0-win-x64.zip');
  assert.strictEqual(packageName('2.1.0', 'darwin'), 'StarkLLM-engine-v2.1.0-mac-arm64.tar.gz');
  assert.match(packageUrl('2.1.0', 'win32'), /\/releases\/download\/v2\.1\.0\/StarkLLM-engine-v2\.1\.0-win-x64\.zip$/);
});

test('without Docker on Windows the engine runs without Docker', () => {
  // owner decision 2026-11-16: the engine without Docker is the default for everyone on Windows, Docker users too
  assert.strictEqual(engineMode({ env: {}, platform: 'win32' }), 'native');
  assert.strictEqual(engineMode({ env: {}, platform: 'win32', choice: null }), 'native', 'existing Docker installs switch too');
  assert.strictEqual(engineMode({ env: {}, platform: 'win32', choice: 'docker' }), 'docker', 'Docker is the advanced choice');
  assert.strictEqual(engineMode({ env: {}, platform: 'win32', choice: 'native' }), 'native');
  assert.strictEqual(engineMode({ env: {}, platform: 'linux' }), 'docker', 'there is no package for Linux');
  assert.strictEqual(engineMode({ env: {}, platform: 'darwin' }), 'native', 'macOS never falls back to Docker by itself');
  assert.strictEqual(engineMode({ env: { STARKLLM_ENGINE: 'docker' }, platform: 'darwin' }), 'docker');
  assert.strictEqual(engineMode({ env: { STARKLLM_ENGINE: 'native' }, platform: 'win32', choice: 'docker' }), 'native');
  assert.strictEqual(engineMode({ env: { STARKLLM_ENGINE: 'docker' }, platform: 'win32', choice: 'native' }), 'docker');
});

test('the engine choice is kept in settings.json next to the other settings', () => {
  const dir = tmp();
  const file = path.join(dir, 'settings.json');
  assert.strictEqual(readEngineChoice(file), null, 'no file: no choice');
  fs.writeFileSync(file, JSON.stringify({ updateCheck: true }));
  assert.strictEqual(readEngineChoice(file), null);
  assert.strictEqual(writeEngineChoice(file, 'docker'), 'docker');
  assert.deepStrictEqual(JSON.parse(fs.readFileSync(file, 'utf8')), { updateCheck: true, engine: 'docker' }, 'other settings stay');
  assert.strictEqual(readEngineChoice(file), 'docker');
  writeEngineChoice(file, 'native');
  assert.strictEqual(readEngineChoice(file), 'native');
  fs.writeFileSync(file, JSON.stringify({ engine: 'kubernetes' }));
  assert.strictEqual(readEngineChoice(file), null, 'unknown values are ignored');
  fs.writeFileSync(file, '{broken');
  assert.strictEqual(readEngineChoice(file), null);
});

function fakeBundle(resources, version = '9.9.9') {
  const dir = path.join(resources, 'engine-native');
  fs.mkdirSync(path.dirname(pythonPath(dir)), { recursive: true });
  fs.writeFileSync(pythonPath(dir), 'exe');
  fs.writeFileSync(path.join(dir, 'engine.json'), JSON.stringify({ version }));
  return dir;
}

test('the engine package inside the installer is found, an incomplete one is not', () => {
  const resources = tmp();
  assert.strictEqual(bundledPackage(resources), null);
  assert.strictEqual(bundledPackage(null), null);
  const dir = fakeBundle(resources);
  assert.strictEqual(bundledPackage(resources), dir);
  fs.rmSync(pythonPath(dir));
  assert.strictEqual(bundledPackage(resources), null, 'no python.exe: not usable');
});

test('with the package in the installer nothing is downloaded, and old downloaded copies are removed', async () => {
  const resources = tmp();
  const bundled = fakeBundle(resources, '9.9.9');
  const base = tmp();
  fs.mkdirSync(path.join(base, '2.1.2', 'runtime'), { recursive: true });
  fs.writeFileSync(path.join(base, 'StarkLLM-engine-v2.1.2-win-x64.zip.part'), 'half');
  fs.mkdirSync(path.join(base, 'pycache'));
  const f = fakeDeps();
  const logs = [];
  const dir = await ensurePackage('9.9.9', base, { deps: f.deps, env: {}, bundled, log: (l) => logs.push(l) });
  assert.strictEqual(dir, bundled);
  assert.deepStrictEqual(f.calls, [], 'no download, no unpacking');
  assert.ok(!fs.existsSync(path.join(base, '2.1.2')), 'the old unpacked copy is gone');
  assert.ok(!fs.existsSync(path.join(base, 'StarkLLM-engine-v2.1.2-win-x64.zip.part')), 'the unfinished download is gone');
  assert.ok(fs.existsSync(path.join(base, 'pycache')), 'the Python cache stays');
  assert.ok(logs.some((l) => /removed the downloaded engine copy/.test(l)));
});

test('a test package (STARKLLM_ENGINE_PACKAGE) still wins over the bundled one', async () => {
  const resources = tmp();
  const bundled = fakeBundle(resources, '9.9.9');
  const base = tmp();
  const f = fakeDeps();
  fs.writeFileSync(path.join(base, 'local.zip'), 'zip');
  const dir = await ensurePackage('9.9.9', base, { deps: f.deps, env: { STARKLLM_ENGINE_PACKAGE: path.join(base, 'local.zip') }, bundled });
  assert.notStrictEqual(dir, bundled);
});

test('removing downloaded copies leaves other things alone and copes with a missing folder', () => {
  removeDownloadedPackages(path.join(tmp(), 'does-not-exist'));
  const base = tmp();
  fs.mkdirSync(path.join(base, '2.0.16'));
  fs.writeFileSync(path.join(base, 'notes.txt'), 'x');
  removeDownloadedPackages(base);
  assert.deepStrictEqual(fs.readdirSync(base), ['notes.txt']);
});

test('the checksum file is read in sha256sum format', () => {
  const h = 'a'.repeat(64);
  assert.strictEqual(parseSha256(`${h}  StarkLLM-engine.zip\n`), h);
  assert.strictEqual(parseSha256(h.toUpperCase()), h);
  assert.strictEqual(parseSha256('not a checksum'), null);
});

test('downloads, checks and unpacks the package of the app version, with progress', async () => {
  const base = tmp();
  const { deps, calls } = fakeDeps();
  const seen = [];
  const dir = await ensurePackage('2.1.0', base, { env: {}, deps, onStatus: (t, f) => seen.push([t, f]) });
  assert.strictEqual(dir, path.join(base, '2.1.0'));
  assert.ok(fs.existsSync(path.join(dir, 'engine.json')));
  assert.deepStrictEqual(calls, [packageUrl('2.1.0') + '.sha256', packageUrl('2.1.0')]);
  assert.ok(seen.some(([t, f]) => /Downloading the StarkLLM engine: 100 %/.test(t) && f === 1));
  assert.deepStrictEqual(fs.readdirSync(base), ['2.1.0'], 'the downloaded zip is removed');
});

test('an unpacked package is used again without a download', async () => {
  const base = tmp();
  const first = fakeDeps();
  await ensurePackage('2.1.0', base, { env: {}, deps: first.deps });
  const second = fakeDeps();
  await ensurePackage('2.1.0', base, { env: {}, deps: second.deps });
  assert.deepStrictEqual(second.calls, []);
});

test('a damaged download is refused and not unpacked', async () => {
  const base = tmp();
  const { deps } = fakeDeps({ shaText: `${'0'.repeat(64)}  pkg.zip` });
  await assert.rejects(ensurePackage('2.1.0', base, { env: {}, deps }), /damaged/);
  assert.ok(!fs.existsSync(path.join(base, '2.1.0')));
});

test('an incomplete package is refused', async () => {
  const base = tmp();
  const { deps } = fakeDeps({ unzipOk: false });
  await assert.rejects(ensurePackage('2.1.0', base, { env: {}, deps }), /incomplete/);
  assert.ok(!fs.existsSync(path.join(base, '2.1.0')));
});

test('a new version replaces the old package', async () => {
  const base = tmp();
  await ensurePackage('2.0.9', base, { env: {}, deps: fakeDeps().deps });
  await ensurePackage('2.1.0', base, { env: {}, deps: fakeDeps().deps });
  assert.deepStrictEqual(fs.readdirSync(base), ['2.1.0']);
});

test('a local package (tests) is unpacked without a download and kept', async () => {
  const base = tmp();
  const zip = path.join(tmp(), 'local.zip');
  fs.writeFileSync(zip, 'local');
  const { deps, calls } = fakeDeps();
  await ensurePackage('2.1.0', base, { env: { STARKLLM_ENGINE_PACKAGE: zip }, deps });
  assert.deepStrictEqual(calls, []);
  assert.ok(fs.existsSync(zip));
});

test('the engine gets the UI, the knowledge base folder, Ollama and the chosen models', () => {
  const env = nativeEnv('C:\\pkg', {
    kbDir: 'C:\\Users\\a\\Documents\\StarkLLM Knowledge Base', secret: 's', build: 'native-1', ollamaUrl: 'http://127.0.0.1:11434',
    env: { DEFAULT_TEXT_MODEL: 'qwen3.8:27b', DEFAULT_EMBEDDING_MODEL: 'nomic-embed-text', DEFAULT_VISION_MODEL: 'qwen3.8:27b' }
  });
  assert.strictEqual(env.STARKLLM_STATIC_DIR, path.join('C:\\pkg', 'ui'));
  assert.strictEqual(env.KB_DATA_DIR, 'C:\\Users\\a\\Documents\\StarkLLM Knowledge Base');
  assert.strictEqual(env.OLLAMA_BASE_URL, 'http://127.0.0.1:11434');
  assert.strictEqual(env.STARKLLM_ENGINE_BUILD, 'native-1');
  assert.strictEqual(env.DEFAULT_TEXT_MODEL, 'qwen3.8:27b');
  assert.strictEqual(env.SECRET_KEY, 's');
  assert.strictEqual(env.DO_NOT_TRACK, '1');
});

test('the engine of the app never runs as the eval build, even when the PC has the variable set', () => {
  for (const platform of ['win32', 'darwin', 'linux']) {
    const env = nativeEnv('C:\\pkg', { kbDir: 'k', secret: 's', build: 'b', ollamaUrl: 'u', platform, env: { STARKLLM_EVAL_BUILD: '1' } });
    assert.strictEqual(env.STARKLLM_EVAL_BUILD, '', platform);
  }
});

test('the engine package download is announced to the network layer and listed', async () => {
  const base = tmp();
  const guard = createGuard({ dir: null });
  const { deps } = fakeDeps({ hop: 'https://release-assets.githubusercontent.com/x' });
  await ensurePackage('2.1.0', base, { env: {}, deps: { ...deps, guard } });
  const rows = guard.list();
  assert.ok(rows.length >= 2);
  assert.ok(rows.every((r) => r.feature === 'engine_download' && r.outcome === 'ok'), JSON.stringify(rows));
  assert.ok(rows.some((r) => r.host === 'github.com'));
  assert.ok(rows.some((r) => r.host === 'release-assets.githubusercontent.com'), 'the host GitHub redirects to is listed too');
});

test('fully offline: the engine package is not downloaded, and the refusal is listed', async () => {
  const base = tmp();
  const guard = createGuard({ dir: null });
  guard.setOffline(true);
  const { deps, calls } = fakeDeps();
  await assert.rejects(ensurePackage('2.1.0', base, { env: {}, deps: { ...deps, guard } }), (e) => e.code === 'STARKLLM_OFFLINE');
  assert.deepStrictEqual(calls, [], 'nothing was sent');
  const rows = guard.list();
  assert.strictEqual(rows.length, 1);
  assert.strictEqual(rows[0].outcome, 'blocked');
  assert.strictEqual(rows[0].feature, 'engine_download');
  assert.ok(!fs.existsSync(path.join(base, '2.1.0')));
});

test('fully offline: an engine package already on this PC starts without any connection', async () => {
  const base = tmp();
  await ensurePackage('2.1.0', base, { env: {}, deps: fakeDeps().deps });
  const guard = createGuard({ dir: null });
  guard.setOffline(true);
  const second = fakeDeps();
  const dir = await ensurePackage('2.1.0', base, { env: {}, deps: { ...second.deps, guard } });
  assert.strictEqual(dir, path.join(base, '2.1.0'));
  assert.deepStrictEqual(second.calls, []);
  assert.deepStrictEqual(guard.list(), []);
});

test('the engine without Docker names its own port, whatever the environment says', () => {
  assert.strictEqual(nativeEnv('C:\\\\engine', { secret: 's', build: 'b', env: { STARKLLM_PUBLISHED_PORTS: '1,2' } }).STARKLLM_PUBLISHED_PORTS, '');
});

test('the engine without Docker gets the offline switch and the cloud-sync note like the Docker engine', () => {
  const on = nativeEnv('C:\\pkg', { kbDir: 'C:\\kb', secret: 's', build: 'native-1', ollamaUrl: 'http://127.0.0.1:11434', offline: true, kbSync: 'OneDrive', env: {} });
  assert.strictEqual(on.STARKLLM_OFFLINE, '1');
  assert.strictEqual(on.STARKLLM_KB_SYNC, 'OneDrive');
  const off = nativeEnv('C:\\pkg', { kbDir: 'C:\\kb', secret: 's', build: 'native-1', ollamaUrl: 'http://127.0.0.1:11434', env: {} });
  assert.strictEqual(off.STARKLLM_OFFLINE, '');
  assert.ok(!('TZ' in off), 'Python on Windows uses the PC time zone itself');
  // owner decision 2026-11-16: no code runner without Docker's isolation
  assert.strictEqual(off.STARKLLM_CODE_RUNNER, 'off');
  assert.strictEqual(nativeEnv('C:\\pkg', { kbDir: 'C:\\kb', secret: 's', build: 'b', env: { STARKLLM_CODE_RUNNER: 'on' } }).STARKLLM_CODE_RUNNER, 'off', 'not even when set outside');
  assert.ok(!('STARKLLM_PYCACHE' in off));
  assert.strictEqual(nativeEnv('C:\\pkg', { kbDir: 'C:\\kb', secret: 's', build: 'b', pycache: 'C:\\cache', env: {} }).STARKLLM_PYCACHE, 'C:\\cache');
});

test('a file blocked by Smart App Control is named (2.2.0 test on the MSI, German Windows)', () => {
  const lines = [
    'Traceback (most recent call last):',
    '  File "C:\\Users\\x\\AppData\\Local\\Programs\\StarkLLM\\resources\\engine-native\\runtime\\Lib\\site-packages\\ctranslate2\\__init__.py", line 53, in <module>',
    '    from ctranslate2._ext import (',
    'ImportError: DLL load failed while importing _ext: Eine Anwendungssteuerungsrichtlinie hat diese Datei blockiert.'
  ];
  assert.equal(blockedFile(lines), 'ctranslate2 / _ext');
  assert.equal(blockedFile(['ImportError: DLL load failed while importing _ext: An Application Control policy has blocked this file.']), '_ext');
  assert.equal(blockedFile(['INFO: Application startup complete.']), null);
});

test('only the last start of the engine is read: an old error in the log is not taken as new (N22)', () => {
  const log = [
    `${START_MARKER}2026-11-17T12:29:00.000Z (port 5173)`,
    'ImportError: DLL load failed while importing _ext: Eine Anwendungssteuerungsrichtlinie hat diese Datei blockiert.',
    `${START_MARKER}2026-11-17T13:53:09.000Z (port 5173)`,
    'INFO:     Started server process'
  ];
  assert.deepEqual(lastRun(log), ['INFO:     Started server process']);
  assert.equal(blockedFile(lastRun(log)), null);
  assert.deepEqual(lastRun(['a', 'b']), ['a', 'b'], 'a log from before the marker: everything');
});

test('macOS: the engine runs the package\'s own Python, isolated, in its own process group', () => {
  const dir = tmp();
  const calls = [];
  const env = nativeEnv('/pkg', { kbDir: '/kb', secret: 's', build: 'b', ollamaUrl: 'u', pycache: '/cache/pyc', env: { PYTHONPATH: '/evil', PYTHONHOME: '/evil', PYTHONDONTWRITEBYTECODE: '', HOME: '/Users/a' }, platform: 'darwin' });
  for (const k of ['PYTHONPATH', 'PYTHONHOME', 'PYTHONDONTWRITEBYTECODE']) assert.ok(!(k in env), k);
  assert.strictEqual(env.HOME, '/Users/a');
  assert.strictEqual(env.PYTHONPYCACHEPREFIX, '/cache/pyc', 'every Python the engine starts: no cache files in the .app');
  const spawnImpl = (cmd, args, opts) => { calls.push({ cmd, args, opts }); return { on() {}, exitCode: 0 }; };
  startNative('/pkg', { port: 5173, userDir: dir, env, logFile: path.join(dir, 'engine.log'), spawnImpl, platform: 'darwin' });
  startNative('/pkg', { port: 5173, userDir: dir, env: {}, logFile: path.join(dir, 'engine.log'), spawnImpl, platform: 'win32' });
  assert.strictEqual(calls[0].cmd, path.join('/pkg', 'runtime', 'bin', 'python3'));
  assert.deepStrictEqual(calls[0].args.slice(0, 5), ['-s', '-P', '-u', '-X', 'utf8']);
  assert.ok(!calls[0].args.includes('-I'), 'a child started by multiprocessing would write into the .app');
  assert.strictEqual(calls[0].opts.detached, true);
  assert.strictEqual(calls[1].cmd, path.join('/pkg', 'runtime', 'python.exe'));
  assert.deepStrictEqual(calls[1].args, [path.join('/pkg', 'backend', 'serve_native.py'), '--port', '5173'], 'Windows as before');
  assert.ok(!('detached' in calls[1].opts));
  const win = nativeEnv('/pkg', { kbDir: '/kb', secret: 's', build: 'b', ollamaUrl: 'u', pycache: '/c', env: { PYTHONPATH: 'D:/py' }, platform: 'win32' });
  assert.ok(!('PYTHONPYCACHEPREFIX' in win));
  assert.strictEqual(win.PYTHONPATH, 'D:/py', 'Windows as before');
  assert.deepStrictEqual(pythonArgs('win32'), []);
});

test('the engine folder is outside the program folder on every system', () => {
  assert.strictEqual(engineBase({ platform: 'darwin', home: '/Users/a' }), path.join('/Users/a', 'Library', 'Caches', 'StarkLLM', 'engine'));
  assert.strictEqual(engineBase({ platform: 'win32', env: { LOCALAPPDATA: '/lad' }, home: '/h' }), path.join('/lad', 'StarkLLM', 'engine'));
});

test('macOS: stopping asks the whole process group first and forces what is left', () => {
  const run = (states) => {
    const sent = [];
    let i = 0;
    let waited = 0;
    stopGroup(42, { kill: (pid, sig) => { sent.push([pid, sig]); }, state: () => states[Math.min(i++, states.length - 1)], pause: () => { waited += 1; } });
    return { sent, waited };
  };
  assert.deepStrictEqual(run(['S', 'S', 'Z']), { sent: [[-42, 'SIGTERM'], [-42, 'SIGKILL']], waited: 2 });
  assert.strictEqual(run(['']).waited, 0, 'already gone');
  assert.strictEqual(run(['S']).waited, 20, 'never longer than 3 seconds');
  const sent = [];
  stopGroup(42, { kill: (pid, sig) => { sent.push(sig); throw new Error('ESRCH'); }, state: () => 'S', pause: () => assert.fail('nothing to wait for') });
  assert.deepStrictEqual(sent, ['SIGTERM']);
});

test('a library macOS refuses is named like a file Windows blocks', () => {
  const lines = ['  File "/Applications/StarkLLM.app/Contents/Resources/engine-native/runtime/lib/python3.11/site-packages/ctranslate2/__init__.py", line 1, in <module>',
    'ImportError: dlopen(/x/_ext.so, 0x0002): tried: /x/_ext.so (code signature invalid in <1> /x/_ext.so (errno=1))'];
  assert.strictEqual(blockedFile(lines), 'ctranslate2');
});

test('an Intel Mac is told that it needs Apple silicon, before anything is downloaded', () => {
  assert.strictEqual(unsupportedMac({ platform: 'darwin', arch: 'x64' }), true);
  assert.strictEqual(unsupportedMac({ platform: 'darwin', arch: 'arm64' }), false);
  assert.strictEqual(unsupportedMac({ platform: 'win32', arch: 'x64' }), false);
  const src = fs.readFileSync(path.join(__dirname, '..', 'engine.js'), 'utf8');
  const start = src.slice(src.indexOf('async function startNativeEngine('), src.indexOf('// Going back to the previous engine'));
  const at = start.indexOf('native.unsupportedMac()');
  assert.ok(at > 0 && at < start.indexOf('ensureOllama(') && at < start.indexOf('ensurePackage('), 'no model and no package is fetched first');
});

test('Windows: the engine is asked to end and waited for, and ended by force when it does not', () => {
  const file = path.join(tmp(), 'engine-stop');
  let n = 0;
  assert.strictEqual(askToStop(42, file, { alive: () => { assert.ok(fs.existsSync(file)); return ++n < 4; }, pause: () => {} }), true);
  assert.strictEqual(n, 4);
  assert.ok(!fs.existsSync(file), 'the next engine is not asked to end');
  let waited = 0;
  assert.strictEqual(askToStop(42, file, { alive: () => true, pause: () => { waited++; } }), false);
  assert.strictEqual(waited, 50, 'at most 5 seconds');
  assert.strictEqual(askToStop(42, null, { alive: () => assert.fail('nothing to ask') }), false);
  assert.strictEqual(askToStop(42, path.join(tmp(), 'no', 'folder', 'x'), { alive: () => assert.fail('not asked') }), false);
});

test('Windows: the engine is told which file asks it to end; the other systems have signals', () => {
  const dir = tmp();
  const seen = [];
  const spawnImpl = (cmd, args, opts) => { seen.push(opts.env); return { on: () => {}, pid: 1, exitCode: 0 }; };
  for (const platform of ['win32', 'darwin', 'linux']) startNative('/pkg', { port: 1, userDir: dir, env: { A: '1' }, logFile: path.join(dir, 'engine.log'), spawnImpl, platform });
  assert.deepStrictEqual(seen, [{ A: '1', STARKLLM_STOP_FILE: path.join(dir, 'engine-stop') }, { A: '1' }, { A: '1' }]);
  const src = fs.readFileSync(path.join(__dirname, '..', 'native-engine.js'), 'utf8');
  assert.ok(src.indexOf('askToStop(child.pid') < src.indexOf("execFileSync(system32('taskkill')"), 'asked before it is ended by force');
  assert.match(fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf8'), /'session-end', \(\) => stopNativeEngine\(\)/);
});

test('onnxruntime reports nothing: the variable is set on every system, whatever the user environment says', () => {
  for (const platform of ['win32', 'darwin', 'linux']) {
    const env = nativeEnv('/pkg', { kbDir: '/kb', secret: 's', build: 'b', ollamaUrl: 'u', env: { ORT_DISABLE_TELEMETRY: '0' }, platform });
    assert.strictEqual(env.ORT_DISABLE_TELEMETRY, '1', platform);
  }
});

test('Mac: an engine that an earlier run left behind is ended when it is the Python of our package and ours', async () => {
  const { stopLeftEngine } = require('../native-engine');
  const dirs = ['/Applications/StarkLLM.app/Contents/Resources/engine-native', '/Users/x/Library/Caches/StarkLLM/engine'];
  const uid = 501;
  const run = async (ps, lsof = 'p4711\n') => {
    const ended = [];
    const exec = (file, _args) => { assert.ok(file.startsWith('/usr/') || file.startsWith('/bin/')); if (file.endsWith('lsof')) { if (lsof === null) throw new Error('none'); return lsof; } return ps; };
    const r = await stopLeftEngine(5173, dirs, { platform: 'darwin', exec, uid, stop: (pid) => ended.push(pid) });
    return [r, ended];
  };
  assert.deepEqual(await run(`  501 ${dirs[0]}/runtime/bin/python3.11\n`), [true, [4711]]);
  assert.deepEqual(await run(`501 ${dirs[1]}/2.7.0/runtime/bin/python3\n`), [true, [4711]], 'the package of the version before');
  for (const [ps, lsof] of [[`502 ${dirs[0]}/runtime/bin/python3`], ['501 /usr/bin/python3'], [`501 ${dirs[0]}-other/runtime/bin/python3`], [`501 ${dirs[0]}/../runtime/bin/python3`],
    [`501 ${dirs[0]}/other/tool`], ['501 python3'], [''], [`501 ${dirs[0]}/runtime/bin/python3`, null], [`501 ${dirs[0]}/runtime/bin/python3`, ''], [`501 ${dirs[0]}/runtime/bin/python3`, 'p1\n']]) {
    assert.deepEqual(await run(ps, lsof), [false, []], `${ps} ${lsof}`);
  }
});

test('an installed app without its engine files takes none from elsewhere; with the checksum of its build only that one', async () => {
  const native = require('../native-engine');
  const base = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-missing-'));
  // an unpacked copy from before, a local package and another place for downloads: none of them counts
  fs.mkdirSync(path.dirname(pythonPath(path.join(base, '2.1.0'))), { recursive: true });
  fs.writeFileSync(pythonPath(path.join(base, '2.1.0')), '');
  fs.writeFileSync(path.join(base, '2.1.0', 'engine.json'), '{"version":"2.1.0"}');
  const asked = [];
  const deps = (bytes) => ({ download: async (url, file) => { asked.push(url); fs.writeFileSync(file, url.endsWith('.sha256') ? `${crypto.createHash('sha256').update(bytes).digest('hex')}  x` : bytes); return { bytes: 1 }; },
    unzip: async (_z, dir) => { fs.writeFileSync(path.join(dir, 'engine.json'), '{"version":"2.1.0"}'); fs.mkdirSync(path.dirname(pythonPath(dir)), { recursive: true }); fs.writeFileSync(pythonPath(dir), ''); }, guard: { begin: () => ({ finish() {}, fail() {} }) } });
  const local = path.join(base, 'own.zip');
  fs.writeFileSync(local, 'x');
  for (const env of [{}, { STARKLLM_ENGINE_PACKAGE: local }]) {
    await assert.rejects(native.ensurePackage('2.1.0', base, { env, deps: deps('evil'), packaged: true }), (e) => e.code === 'STARKLLM_ENGINE_MISSING');
  }
  assert.deepEqual(asked, [], 'nothing is asked for');
  // the build says which package it is: another one is refused also when its own checksum fits
  const good = crypto.createHash('sha256').update('good').digest('hex');
  await assert.rejects(native.ensurePackage('2.1.0', base, { env: {}, deps: deps('evil'), packaged: true, expected: good }), (e) => e.code === 'STARKLLM_ENGINE_MISSING');
  assert.ok(asked.length === 1 && asked[0].startsWith('https://github.com/StarkChristian/StarkLLM/releases/download/v2.1.0/') && !asked[0].endsWith('.sha256'), String(asked));
  assert.equal(await native.ensurePackage('2.1.0', base, { env: {}, deps: deps('good'), packaged: true, expected: good }), path.join(base, '2.1.0'));
  asked.length = 0;
  assert.equal(await native.ensurePackage('2.1.0', base, { env: {}, deps: deps('good'), packaged: true, expected: good }), path.join(base, '2.1.0'));
  assert.deepEqual(asked, [], 'not again at every start');
  // its own files: as always
  const own = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-own-'));
  fs.writeFileSync(path.join(own, 'engine.json'), '{"version":"2.1.0"}');
  assert.equal(await native.ensurePackage('2.1.0', base, { env: { STARKLLM_ENGINE_PACKAGE: local }, deps: deps('evil'), packaged: true, bundled: own }), own);
  // what the build wrote
  const name = native.packageName('2.1.0');
  for (const [text, want] of [[JSON.stringify({ name, sha256: good }), good], [JSON.stringify({ name: 'other', sha256: good }), null], [JSON.stringify({ name, sha256: 'x' }), null], ['{', null]]) {
    fs.writeFileSync(path.join(base, 'engine-package.json'), text);
    assert.equal(native.expectedPackage(base, name), want);
  }
  assert.equal(native.expectedPackage(path.join(base, 'none'), name), null);
  const src = fs.readFileSync(path.join(__dirname, '..', 'engine.js'), 'utf8');
  assert.match(src, /packaged: app\.isPackaged,/);
  for (const d of [base, own]) fs.rmSync(d, { recursive: true, force: true });
});

// The update test 2.7.2 -> 2.8.0 (Windows, 8 Dec 2026): the first start after the update ended with "No module named
// 'sqlalchemy'" and Retry worked. The engine is started only when its package is complete, and once more by itself
// when it still ends at once for a missing module.
function partialPackage(platform = 'win32') {
  const dir = tmp();
  fs.mkdirSync(path.dirname(pythonPath(dir, platform)), { recursive: true });
  fs.writeFileSync(pythonPath(dir, platform), 'exe');
  fs.writeFileSync(path.join(dir, 'engine.json'), '{"version":"2.8.1"}');
  if (platform === 'darwin') fs.mkdirSync(path.join(dir, 'runtime', 'lib', 'python3.11'), { recursive: true });
  return dir;
}

function addCore(dir, platform = 'win32', skip = []) {
  for (const p of ['sqlalchemy', 'alembic', 'fastapi', 'starlette', 'pydantic', 'pydantic_core', 'uvicorn']) {
    if (!skip.includes(p)) fs.mkdirSync(path.join(sitePackages(dir, platform), p), { recursive: true });
  }
  fs.mkdirSync(path.join(dir, 'backend', 'app'), { recursive: true });
  for (const f of ['backend/serve_native.py', 'backend/app/main.py', 'backend/alembic.ini']) fs.writeFileSync(path.join(dir, ...f.split('/')), '');
}

test('an engine package without its Python packages is not complete, even with engine.json and python.exe', () => {
  for (const platform of ['win32', 'darwin']) {
    const dir = partialPackage(platform);
    const sp = platform === 'darwin' ? 'runtime/lib/python3.11/site-packages' : 'runtime/Lib/site-packages';
    assert.ok(missingParts(dir, platform).includes(`${sp}/sqlalchemy`), platform);
    addCore(dir, platform, ['sqlalchemy']);
    assert.deepStrictEqual(missingParts(dir, platform), [`${sp}/sqlalchemy`], platform);
    addCore(dir, platform);
    assert.deepStrictEqual(missingParts(dir, platform), [], platform);
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

test('the package names its own parts (engine-files.json); paths cannot leave the package', () => {
  const dir = partialPackage();
  const list = { required: ['runtime/Lib/site-packages/sqlalchemy', 'runtime/Lib/site-packages/zstandard', 'ui/index.html', '../../outside'] };
  fs.writeFileSync(path.join(dir, 'engine-files.json'), '\uFEFF' + JSON.stringify(list));
  assert.deepStrictEqual(missingParts(dir, 'win32'), ['runtime/Lib/site-packages/sqlalchemy', 'runtime/Lib/site-packages/zstandard', 'ui/index.html']);
  fs.mkdirSync(path.join(dir, 'runtime', 'Lib', 'site-packages', 'sqlalchemy'), { recursive: true });
  fs.mkdirSync(path.join(dir, 'runtime', 'Lib', 'site-packages', 'zstandard'), { recursive: true });
  fs.mkdirSync(path.join(dir, 'ui'));
  fs.writeFileSync(path.join(dir, 'ui', 'index.html'), '');
  assert.deepStrictEqual(missingParts(dir, 'win32'), [], 'only the listed parts count; the core list is not used then');
  fs.writeFileSync(path.join(dir, 'engine-files.json'), '{broken');
  assert.ok(missingParts(dir, 'win32').includes('runtime/Lib/site-packages/alembic'), 'a broken list: the core list');
  fs.rmSync(dir, { recursive: true, force: true });
});

test('the start waits while the installer still copies engine files, and not at all for a complete package', async () => {
  const dir = partialPackage();
  let clock = 0;
  const waits = [];
  let sleeps = 0;
  const done = await waitForPackage(dir, {
    platform: 'win32', now: () => clock, onWait: (m) => waits.push(m.length),
    sleep: async (ms) => { clock += ms; sleeps++; if (sleeps === 2) addCore(dir, 'win32', ['uvicorn']); if (sleeps === 4) addCore(dir); }
  });
  assert.deepStrictEqual(done, { ok: true, missing: [] });
  assert.strictEqual(sleeps, 4);
  assert.deepStrictEqual(waits, [10], 'the start screen is told once');
  let slept = 0;
  assert.deepStrictEqual(await waitForPackage(dir, { platform: 'win32', sleep: async () => { slept++; }, onWait: () => assert.fail('complete') }), { ok: true, missing: [] });
  assert.strictEqual(slept, 0, 'a complete package starts at once');
  fs.rmSync(dir, { recursive: true, force: true });
});

test('the wait ends when no file arrives for a minute, and after five minutes at most', async () => {
  const dir = partialPackage();
  let clock = 0;
  const still = await waitForPackage(dir, { platform: 'win32', now: () => clock, sleep: async (ms) => { clock += ms; } });
  assert.strictEqual(still.ok, false);
  assert.ok(still.missing.includes('runtime/Lib/site-packages/sqlalchemy'));
  assert.ok(clock >= 60000 && clock < 70000, `gave up after ${clock} ms`);
  // files keep arriving, one every few seconds, but never all of them
  const parts = Array.from({ length: 400 }, (_, i) => `runtime/Lib/site-packages/p${i}`);
  fs.writeFileSync(path.join(dir, 'engine-files.json'), JSON.stringify({ required: parts }));
  clock = 0;
  let n = 0;
  const slow = await waitForPackage(dir, { platform: 'win32', now: () => clock, sleep: async (ms) => { clock += ms; fs.mkdirSync(path.join(dir, 'runtime', 'Lib', 'site-packages', `p${n++}`), { recursive: true }); } });
  assert.strictEqual(slow.ok, false);
  assert.ok(clock >= 300000 && clock < 310000, `gave up after ${clock} ms`);
  fs.rmSync(dir, { recursive: true, force: true });
});

test('a module the engine did not find is read from its log', () => {
  const lines = [
    'Traceback (most recent call last):',
    '  File "C:\\Users\\x\\AppData\\Local\\Programs\\StarkLLM\\resources\\engine-native\\backend\\serve_native.py", line 184, in main',
    '  File "C:\\Users\\x\\AppData\\Local\\Programs\\StarkLLM\\resources\\engine-native\\backend\\app\\db\\session.py", line 1, in <module>',
    "ModuleNotFoundError: No module named 'sqlalchemy'"
  ];
  assert.strictEqual(missingModule(lines), 'sqlalchemy');
  assert.strictEqual(missingModule(["ModuleNotFoundError: No module named 'sqlalchemy.cyextension'"]), 'sqlalchemy.cyextension');
  assert.strictEqual(missingModule(['ImportError: DLL load failed while importing _ext: An Application Control policy has blocked this file.']), null);
  assert.strictEqual(missingModule([]), null);
});

test('the desktop app waits for a complete package before Python starts', () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'engine.js'), 'utf8');
  const start = src.slice(src.indexOf('async function startNativeEngine('), src.indexOf('// Going back to the previous engine'));
  const wait = start.indexOf('native.waitForPackage(dir');
  assert.ok(wait > start.indexOf('native.ensurePackage(') && wait < start.indexOf('native.startNative('), 'checked before the first start');
  assert.ok(start.indexOf('startWithRetry(') > wait, 'started through native-start.js');
});

// a fake engine for native-start.js: each start() ends with the next exit code (null: it answers)
function fakeStart(plan, logs) {
  const { EventEmitter } = require('events');
  const calls = { starts: 0, waits: 0, stops: 0 };
  const native = {
    stopNative: () => { calls.stops++; },
    blockedFile: (lines) => (lines.some((l) => l.includes('blocked')) ? 'x.pyd' : null),
    missingModule: (lines) => (lines.some((l) => l.includes('No module')) ? 'sqlalchemy' : null),
    waitForPackage: async () => { calls.waits++; return { ok: true }; }
  };
  let answering = false;
  const opts = {
    native, dir: 'd', answerMs: 1000, retryPauseMs: 0, slowMs: 1e6, slowText: 'slow', status: () => {}, log: () => {},
    readLog: () => logs[calls.starts - 1] || [],
    start: () => {
      const child = new EventEmitter();
      const code = plan[calls.starts++];
      answering = code === null;
      if (typeof code === 'string') setImmediate(() => child.emit('exit', null, code)); // killed or crashed by a signal
      else if (code !== null) setImmediate(() => child.emit('exit', code));
      return child;
    },
    answers: async () => answering,
    waitFor: async (check) => { for (let i = 0; i < 50; i++) { if (await check()) return true; await new Promise((r) => setImmediate(r)); } return false; }
  };
  return { opts, calls };
}

test('native-start: an engine that answers is started once', async () => {
  const { startWithRetry } = require('../native-start');
  const { opts, calls } = fakeStart([null], []);
  const run = await startWithRetry(opts);
  assert.deepStrictEqual([calls.starts, calls.waits, run.exited, run.timedOut], [1, 0, null, false]);
});

test('native-start: a missing Python module gets one more start after the package is complete', async () => {
  const { startWithRetry } = require('../native-start');
  const { opts, calls } = fakeStart([1, null], [["ModuleNotFoundError: No module named 'sqlalchemy'"]]);
  const run = await startWithRetry(opts);
  assert.deepStrictEqual([calls.starts, calls.waits, run.exited], [2, 1, null]);
});

test('native-start: an engine killed by a signal has ended at once, it is not waited for as if it still ran', async () => {
  const { startWithRetry } = require('../native-start');
  let f = fakeStart(['SIGKILL'], []);
  let run = await startWithRetry(f.opts);
  assert.deepStrictEqual([run.exited, run.timedOut, f.calls.stops, f.calls.starts], ['SIGKILL', false, 0, 1]);
  f = fakeStart(['SIGSEGV', null], [['No module named x']]);      // the second start of a missing module, as for an exit code
  run = await startWithRetry(f.opts);
  assert.deepStrictEqual([f.calls.starts, run.exited], [2, null]);
});

test('native-start: an engine whose port is taken waits for the engine that has it, and takes the port when that one ended', async () => {
  const { startWithRetry, PORT_TAKEN } = require('../native-start');
  // another engine is still starting: it answers after a while, and is used
  let f = fakeStart([PORT_TAKEN], []);
  let looks = 0;
  let run = await startWithRetry({ ...f.opts, port: 1, listening: async () => false, answers: async (r) => r.exited === null && f.calls.starts > 0 && ++looks > 3 });
  assert.deepStrictEqual([run.exited, run.foreign, f.calls.starts, f.calls.stops], [null, false, 1, 0]);
  // it ended before it was ready: the next try has the port; these tries do not count as the two starts
  f = fakeStart([PORT_TAKEN, PORT_TAKEN, PORT_TAKEN, null], []);
  run = await startWithRetry({ ...f.opts, answerMs: 60000, port: 1, listening: async () => false });
  assert.deepStrictEqual([run.exited, run.foreign, f.calls.starts], [null, false, 4]);
  // an engine with another key is told, as before
  f = fakeStart([PORT_TAKEN], []);
  run = await startWithRetry({ ...f.opts, port: 1, listening: async () => true, answers: async (r) => { if (r.exited === null) r.otherKey += 1; return false; } });
  assert.deepStrictEqual([run.otherKey > 1, f.calls.starts], [true, 1]);
});

test('native-start: a program that is no engine of StarkLLM has the port: told after three looks, not waited for', async () => {
  const { startWithRetry, accepts, PORT_TAKEN } = require('../native-start');
  const f = fakeStart([PORT_TAKEN, PORT_TAKEN, PORT_TAKEN, null], []);
  const run = await startWithRetry({ ...f.opts, answerMs: 60000, port: 1, listening: async () => true });
  assert.deepStrictEqual([run.foreign, run.exited, f.calls.starts], [true, PORT_TAKEN, 3]);
  const server = require('net').createServer().listen(0, '127.0.0.1');
  await new Promise((r) => server.on('listening', r));
  const { port } = server.address();
  assert.strictEqual(await accepts(port), true);
  await new Promise((r) => server.close(r));
  assert.strictEqual(await accepts(port), false);
});

test('native-start: at most two starts, and none again for a blocked file or another error', async () => {
  const { startWithRetry } = require('../native-start');
  let f = fakeStart([1, 1, null], [['No module named x'], ['No module named x']]);
  assert.strictEqual((await startWithRetry(f.opts)).exited, 1);
  assert.strictEqual(f.calls.starts, 2, 'no third start');
  f = fakeStart([1, null], [['No module named x', 'An Application Control policy has blocked this file']]);
  assert.strictEqual((await startWithRetry(f.opts)).exited, 1);
  assert.strictEqual(f.calls.starts, 1, 'a blocked file is not started again');
  f = fakeStart([3, null], [['Traceback: something else']]);
  assert.strictEqual((await startWithRetry(f.opts)).exited, 3);
  assert.strictEqual(f.calls.starts, 1);
});

test('native-start: the start screen says when the engine clears what was deleted, once, and keeps it shown', async () => {
  const { startWithRetry, showStep } = require('../native-start');
  const seen = [];
  const f = fakeStart([null], [['2026-12-31 starting', 'STARKLLM-STEP overwrite-deleted']]);
  const t0 = Date.now();   // answers after the slow-start text would have come: the step's text stays
  const run = await startWithRetry({
    ...f.opts, stepLookMs: 1, slowMs: 30, status: (text) => seen.push(text), answers: async () => Date.now() - t0 > 80,
    waitFor: async (check) => { for (let i = 0; i < 500; i++) { if (await check()) return true; await new Promise((r) => setTimeout(r, 2)); } return false; }
  });
  assert.strictEqual(run.exited, null);
  assert.deepStrictEqual(seen, ['Removing traces of deleted documents and chats. This happens once after the update and can take a few minutes...']);
  assert.strictEqual(showStep(['STARKLLM-STEP something-else'], () => assert.fail('no text for an unknown step'), null), null);
  assert.strictEqual(showStep(['no step here'], () => assert.fail('nothing to show'), null), null);
});

test('engine-native.log keeps this start and the two before it, so what the engine wrote is gone after a few starts', () => {
  const { keepLastRuns, START_MARKER: M } = require('../native-engine');
  const dir = tmp();
  const file = path.join(dir, 'engine-native.log');
  assert.strictEqual(keepLastRuns(file), 0, 'no log yet');
  fs.writeFileSync(file, `before markers\n${M}1\nletter-one.pdf\n${M}2\ntwo\nnot at a line start ${M}x\n${M}3\nthree\n${M}4\nfour\n`);
  assert.strictEqual(keepLastRuns(file), 2);
  assert.strictEqual(fs.readFileSync(file, 'utf8'), `${M}3\nthree\n${M}4\nfour\n`);
  assert.strictEqual(keepLastRuns(file), 2, 'two earlier runs: nothing to remove');
  const spawnImpl = () => ({ on() {}, exitCode: 0 });
  for (let i = 0; i < 4; i++) startNative('/pkg', { port: 1, userDir: dir, env: {}, logFile: file, spawnImpl, platform: 'linux' });
  const runs = fs.readFileSync(file, 'utf8').split('\n').filter((l) => l.startsWith(M));
  assert.strictEqual(runs.length, 3, 'three runs after any number of starts');
});

