// StarkLLM without Docker Desktop (roadmap phase 1; the default on Windows since 2.2, and on macOS).
// The engine package (StarkLLM-engine-v<version>-win-x64.zip, built by .github/workflows/native-engine-package.yml and
// attached to every release) holds its own Python, the backend and the built web UI. The installer carries it unpacked
// (resources\engine-native). Builds without it download the package of their version once, check its SHA-256, unpack
// it with tar.exe (part of Windows) and start the engine from it. The download is announced to the network layer (netguard.js, feature
// engine_download) like the Docker image pull: listed in Settings > Privacy, and refused while "fully offline" is on. The engine serves the web UI and the API on one port and keeps its data in
// %APPDATA%\StarkLLM\data, the same folder the Docker engine uses, so chats and documents are the same in both.
// No Electron here, so the tests can use it directly.
const fs = require('fs');
const os = require('os');
const path = require('path');
const crypto = require('crypto');
const { spawn, execFile, execFileSync } = require('child_process');
const { download, powershell } = require('./ollama-install');
const { formatBytes } = require('./progress');
const { getShared } = require('./netguard');
const { system32, APP_CONTROL } = require('./programs');
const { t } = require('./i18n');
const { OFF } = require('./platform-features');

const OFFICIAL = 'https://github.com/StarkChristian/StarkLLM/releases/download';
// for tests and runs from source; an installed app takes its engine from the official place only (ensurePackage)
const RELEASES = process.env.STARKLLM_RELEASES_URL || OFFICIAL;

// The package of this system: Windows on x64, macOS on Apple Silicon.
function packageName(version, platform = process.platform) {
  return platform === 'darwin' ? `StarkLLM-engine-v${version}-mac-arm64.tar.gz` : `StarkLLM-engine-v${version}-win-x64.zip`;
}

function packageUrl(version, platform = process.platform, releases = RELEASES) {
  return `${releases}/v${version}/${packageName(version, platform)}`;
}

// The engine package for macOS is for Apple silicon only: nothing is downloaded or started on an Intel Mac.
function unsupportedMac({ platform = process.platform, arch = process.arch } = {}) {
  return platform === 'darwin' && arch !== 'arm64';
}

// The package's own Python.
function pythonPath(dir, platform = process.platform) {
  return platform === 'darwin' ? path.join(dir, 'runtime', 'bin', 'python3') : path.join(dir, 'runtime', 'python.exe');
}

// Where unpacked packages and Python's cache live: never inside the installed program folder or the .app (a new file
// there breaks its signature).
function engineBase({ platform = process.platform, env = process.env, home = os.homedir() } = {}) {
  if (platform === 'darwin') return path.join(home, 'Library', 'Caches', 'StarkLLM', 'engine');
  return path.join(env.LOCALAPPDATA || path.join(home, 'AppData', 'Local'), 'StarkLLM', 'engine');
}

// "native": use the engine package. Since 2.2 (owner decision 2026-11-16) it is the default on Windows for everyone, new
// and existing installs, with or without Docker Desktop; Docker is an advanced choice (tray menu, saved as "engine" in
// settings.json). STARKLLM_ENGINE=native/docker overrides both. macOS has the same default and no Docker entry in the menu.
// Other systems keep Docker: there is no package for them.
function engineMode({ env = process.env, platform = process.platform, choice = null } = {}) {
  if (env.STARKLLM_ENGINE === 'native' || env.STARKLLM_ENGINE === 'docker') return env.STARKLLM_ENGINE;
  if (platform !== 'win32' && platform !== 'darwin') return 'docker';
  return choice === 'docker' ? 'docker' : 'native';
}

// The engine choice lives in the app's settings.json (the same file as the update setting), key "engine".
function readEngineChoice(settingsFile) {
  try {
    const v = JSON.parse(fs.readFileSync(settingsFile, 'utf8')).engine;
    return v === 'docker' || v === 'native' ? v : null;
  } catch {
    return null;
  }
}

function writeEngineChoice(settingsFile, choice) {
  let s = {};
  try { s = JSON.parse(fs.readFileSync(settingsFile, 'utf8')) || {}; } catch { /* new file */ }
  s.engine = choice === 'docker' ? 'docker' : 'native';
  fs.mkdirSync(path.dirname(settingsFile), { recursive: true });
  fs.writeFileSync(settingsFile, JSON.stringify(s, null, 2));
  return s.engine;
}

// The installer ships the unpacked engine package in resources\engine-native (built by native-engine-package.yml in
// the release pipeline), so the engine works right after the install, without a download. Returns that folder or null
// (development builds and builds without the package: then the package is downloaded as before).
function bundledPackage(resourcesPath, platform = process.platform) {
  if (!resourcesPath) return null;
  const dir = path.join(resourcesPath, 'engine-native');
  return fs.existsSync(path.join(dir, 'engine.json')) && fs.existsSync(pythonPath(dir, platform)) ? dir : null;
}

// The folder with the engine's Python packages.
function sitePackages(dir, platform = process.platform) {
  if (platform !== 'darwin') return path.join(dir, 'runtime', 'Lib', 'site-packages');
  let version = 'python3.11';
  try {
    version = fs.readdirSync(path.join(dir, 'runtime', 'lib')).find((n) => /^python3\.\d+$/.test(n)) || version;
  } catch { /* not there (yet) */ }
  return path.join(dir, 'runtime', 'lib', version, 'site-packages');
}

// What the engine loads before it answers for the first time (serve_native.py: database, migrations, web server).
// Used when the package has no list of its own (engine-files.json, written by native-engine-package.yml since 2.8.1).
const CORE_PACKAGES = ['sqlalchemy', 'alembic', 'fastapi', 'starlette', 'pydantic', 'pydantic_core', 'uvicorn'];

// The parts of the engine package that are not there (relative paths, "/" as separator); [] when it is complete.
// Found in the update test 2.7.2 -> 2.8.0 (Windows, 8 Dec 2026): the first start after the update ended with
// "No module named 'sqlalchemy'", and Retry worked a moment later. The in-app update runs the installer silently (no
// window): it first moves the old files away, then copies thousands of new ones into resources\engine-native. The app
// was started by hand while that copy still ran. bundledPackage only looks for engine.json and python.exe, which are
// there early; an engine started before the last files are in place finds only part of its packages.
function missingParts(dir, platform = process.platform) {
  let wanted = null;
  try {
    const list = JSON.parse(fs.readFileSync(path.join(dir, 'engine-files.json'), 'utf8').replace(/^﻿/, ''));
    if (list && Array.isArray(list.required) && list.required.every((p) => typeof p === 'string')) wanted = list.required;
  } catch { /* an older package (or not copied yet): the core list below */ }
  if (!wanted) {
    const sp = path.relative(dir, sitePackages(dir, platform)).split(path.sep).join('/');
    wanted = [...CORE_PACKAGES.map((p) => `${sp}/${p}`), 'backend/serve_native.py', 'backend/app/main.py', 'backend/alembic.ini'];
  }
  // only places inside the package count
  return wanted.filter((p) => {
    const rel = p.split(/[\\/]/).filter((s) => s && s !== '.');
    return rel.length > 0 && !rel.includes('..') && !/:/.test(p) && !fs.existsSync(path.join(dir, ...rel));
  });
}

/**
 * Waits until the engine package is complete (missingParts is empty). Returns { ok: true } at once for a complete
 * package. Otherwise it looks again every few seconds while files keep arriving, and gives up when nothing arrived
 * for `stillMs` or after `maxMs`: { ok: false, missing }. onWait(missing) is called once, when the wait begins.
 */
async function waitForPackage(dir, { platform = process.platform, onWait = () => {}, log = () => {}, pauseMs = 2000, stillMs = 60000, maxMs = 5 * 60000, sleep = (ms) => new Promise((r) => setTimeout(r, ms)), now = Date.now } = {}) {
  let missing = missingParts(dir, platform);
  if (!missing.length) return { ok: true, missing };
  log(`the engine files are not complete yet (${missing.length} missing, e.g. ${missing.slice(0, 3).join(', ')}); waiting for them`);
  onWait(missing);
  const start = now();
  let changed = start;
  while (now() - start < maxMs && now() - changed < stillMs) {
    await sleep(pauseMs);
    const next = missingParts(dir, platform);
    if (!next.length) {
      log(`the engine files are complete after ${Math.round((now() - start) / 1000)} s`);
      return { ok: true, missing: next };
    }
    if (next.length !== missing.length) changed = now();
    missing = next;
  }
  log(`the engine files are still not complete (${missing.length} missing, e.g. ${missing.slice(0, 3).join(', ')})`);
  return { ok: false, missing };
}

// The Python module the engine did not find at its last start ("ModuleNotFoundError: No module named 'x'"), or null.
function missingModule(lines) {
  for (const l of [].concat(lines || [])) {
    const m = /ModuleNotFoundError: No module named '([^']+)'/.exec(String(l));
    if (m) return m[1];
  }
  return null;
}

// An installed app whose own engine files are missing. It downloads an engine only when its build says which one: the
// checksum beside a download says nothing about who made it.
class EngineMissingError extends Error {
  constructor(why) {
    super(why);
    this.code = 'STARKLLM_ENGINE_MISSING';
  }
}

// resources/engine-package.json of an installed app, written by its build: { "name": ..., "sha256": ... }. Part of what is
// signed or installed with the app.
function expectedPackage(resourcesPath, name) {
  try {
    const p = JSON.parse(fs.readFileSync(path.join(resourcesPath, 'engine-package.json'), 'utf8'));
    return p && p.name === name && /^[0-9a-f]{64}$/.test(p.sha256) ? p.sha256 : null;
  } catch {
    return null;
  }
}

function packageVersion(dir) {
  try {
    return JSON.parse(fs.readFileSync(path.join(dir, 'engine.json'), 'utf8')).version || null;
  } catch {
    return null;
  }
}

function sha256File(file) {
  return new Promise((resolve, reject) => {
    const hash = crypto.createHash('sha256');
    fs.createReadStream(file).on('data', (d) => hash.update(d)).on('end', () => resolve(hash.digest('hex'))).on('error', reject);
  });
}

// "<hex>  <name>" (sha256sum format) -> hex
function parseSha256(text) {
  const m = /^\s*([0-9a-fA-F]{64})\b/.exec(String(text || ''));
  return m ? m[1].toLowerCase() : null;
}

function readText(url, deps, onHop, signal) {
  const tmp = path.join(deps.tmpdir(), `starkllm-${process.pid}-${Date.now()}.sha256`);
  return deps.download(url, tmp, undefined, 5, onHop, signal).then(() => {
    const text = fs.readFileSync(tmp, 'utf8');
    fs.rmSync(tmp, { force: true });
    return text;
  });
}

// tar.exe is part of Windows, /usr/bin/tar part of macOS; both are bsdtar and read .zip and .tar.gz.
function unzip(zip, dir, platform = process.platform) {
  return new Promise((resolve, reject) => {
    execFile(platform === 'darwin' ? '/usr/bin/tar' : system32('tar'), ['-xf', zip, '-C', dir], { windowsHide: true, timeout: 20 * 60 * 1000 }, (err, stdout, stderr) => {
      if (err) reject(new Error(`could not unpack the engine (${String(stderr).trim() || err.message})`));
      else resolve();
    });
  });
}

/**
 * Makes sure the engine package of `version` is unpacked under `baseDir` and returns its folder.
 * A local zip (STARKLLM_ENGINE_PACKAGE, for tests) is used instead of the download.
 * onStatus(text, fraction) shows the progress on the start screen.
 */
async function ensurePackage(version, baseDir, { onStatus = () => {}, log = () => {}, env = process.env, deps = {}, bundled = null, packaged = false, expected: built = null } = {}) {
  const d = { download, unzip, sha256File, tmpdir: require('os').tmpdir, ...deps };
  const guard = d.guard || getShared();
  if (packaged) env = { ...env, STARKLLM_ENGINE_PACKAGE: undefined };
  // the package inside the installer: nothing to download or unpack. Copies downloaded by older versions are removed.
  if (bundled && !env.STARKLLM_ENGINE_PACKAGE) {
    const v = packageVersion(bundled);
    if (v !== version) log(`note: the bundled engine package is version ${v}, the app ${version}`);
    removeDownloadedPackages(baseDir, log);
    return bundled;
  }
  // an installed app without its engine files: not a copy somewhere else, and no download that only its own checksum names
  if (packaged && !built) throw new EngineMissingError('the engine files of the installation are missing');
  const dir = path.join(baseDir, version);
  const stamp = path.join(dir, '.package-sha256');     // which download it came from
  if (fs.existsSync(path.join(dir, 'engine.json')) && fs.existsSync(pythonPath(dir))
    && (!packaged || (fs.existsSync(stamp) && fs.readFileSync(stamp, 'utf8') === built))) return dir;

  fs.mkdirSync(baseDir, { recursive: true });
  let zip = env.STARKLLM_ENGINE_PACKAGE;
  let fromDownload = false;
  if (!zip) {
    zip = path.join(baseDir, packageName(version) + '.part');
    const url = packageUrl(version, process.platform, packaged ? OFFICIAL : RELEASES);
    log(`downloading the engine package ${url}`);
    // recorded in the network list, and refused (OfflineError, before anything is sent) while fully offline
    const purpose = `Download of the StarkLLM engine ${version} (engine package without Docker)`;
    const onHop = (next) => {
      try {
        guard.begin('engine_download', next, purpose + ' (redirect)').finish({});
      } catch {
        // the switch was turned on during the download: the next start refuses; this callback must not throw
      }
    };
    let expected = built;
    if (!expected) {
      const sum = guard.begin('engine_download', url + '.sha256', purpose);
      try {
        expected = parseSha256(await readText(url + '.sha256', d, onHop, sum.signal));
        sum.finish({ status: 200 });
      } catch (e) {
        sum.fail(e);
        throw e;
      }
    }
    if (!expected) throw new Error('the checksum of the engine package could not be read');
    onStatus(t('Downloading the StarkLLM engine...'), null);
    const dl = guard.begin('engine_download', url, purpose);
    try {
      const got = await d.download(url, zip, (done, total) => {
        if (total) onStatus(t('Downloading the StarkLLM engine: {percent} % ({done} of {total})', { percent: Math.floor((done / total) * 100), done: formatBytes(done), total: formatBytes(total) }), done / total);
      }, 5, onHop, dl.signal);
      dl.finish({ status: 200, bytesIn: (got && got.bytes) || null });
    } catch (e) {
      dl.fail(e);
      throw e;
    }
    const actual = await d.sha256File(zip);
    if (actual !== expected) {
      fs.rmSync(zip, { force: true });
      if (built) throw new EngineMissingError('the engine package is not the one this version was built with');
      throw new Error('the downloaded engine package is damaged (wrong checksum); please try again');
    }
    fromDownload = true;
  }

  onStatus(t('Unpacking the StarkLLM engine (about a minute)...'), null);
  const tmp = dir + '.unpacking';
  fs.rmSync(tmp, { recursive: true, force: true });
  fs.mkdirSync(tmp, { recursive: true });
  await d.unzip(zip, tmp);
  if (!fs.existsSync(path.join(tmp, 'engine.json'))) throw new Error('the engine package is incomplete (engine.json is missing)');
  if (packaged) fs.writeFileSync(path.join(tmp, '.package-sha256'), built);
  fs.rmSync(dir, { recursive: true, force: true });
  fs.renameSync(tmp, dir);
  if (fromDownload) fs.rmSync(zip, { force: true });
  // older versions are not needed any more
  for (const e of fs.readdirSync(baseDir, { withFileTypes: true })) {
    if (e.isDirectory() && e.name !== version) fs.rmSync(path.join(baseDir, e.name), { recursive: true, force: true });
  }
  log(`engine package ${version} unpacked to ${dir}`);
  return dir;
}

// Unpacked packages downloaded by versions before the installer carried one (about 870 MB each). Only version folders
// and unfinished downloads are removed; the folder also holds the Python cache (pycache), which stays.
function removeDownloadedPackages(baseDir, log = () => {}) {
  let entries = [];
  try { entries = fs.readdirSync(baseDir, { withFileTypes: true }); } catch { return; }
  for (const e of entries) {
    const p = path.join(baseDir, e.name);
    const isVersion = e.isDirectory() && /^\d+\.\d+\.\d+/.test(e.name);
    const isPart = e.isFile() && /^StarkLLM-engine-v.+\.(zip|tar\.gz)(\.part)?$/.test(e.name);
    if (isVersion || isPart) {
      try {
        fs.rmSync(p, { recursive: true, force: true });
        log(`removed the downloaded engine copy ${p} (the installer carries the engine now)`);
      } catch (err) {
        log(`could not remove ${p}: ${err.message}`);
      }
    }
  }
}

// The same settings docker-compose.yml gives the Docker engine (except TZ: see engine.js startNativeEngine).
// Differences on purpose:
// - STARKLLM_CODE_RUNNER=off: the chat's "Run" button for Python needs the isolation of the Docker container. Without
//   Docker it is off until a real sandbox exists (owner decision 2026-11-16).
// - STARKLLM_PYCACHE: Python's cache goes to the user's folder, never into the installed (signed) program folder
//   (serve_native.py sets sys.pycache_prefix: the package's python311._pth makes Python ignore PYTHON* variables).
// - macOS: the PYTHON* variables of the user are left out and Python's cache folder is set as one, so that every Python
//   the engine starts (read-aloud, multiprocessing) is as isolated as the engine itself and writes nothing into the .app.
function nativeEnv(dir, { kbDir, secret, build, models = {}, ollamaUrl, offline = false, kbSync = '', pycache = null, env = process.env, platform = process.platform }) {
  const extra = pycache ? { STARKLLM_PYCACHE: pycache } : {};
  let base = env;
  if (platform === 'darwin') {
    base = Object.fromEntries(Object.entries(env).filter(([k]) => !k.startsWith('PYTHON')));
    if (pycache) extra.PYTHONPYCACHEPREFIX = pycache;
    extra.STARKLLM_OFF_HERE = (OFF[platform] || []).join(','); // what the app says about itself (about_facts.py)
    extra.STARKLLM_COMPUTER = 'Mac'; // the word in the engine's own texts (backend/app/core/this_computer.py)
    Object.assign(extra, { PYTHONNOUSERSITE: '1', PYTHONSAFEPATH: '1', PYTHONUTF8: '1' });
  }
  return {
    ...base,
    ...extra,
    STARKLLM_CODE_RUNNER: 'off',
    STARKLLM_EVAL_BUILD: '', // the eval build is for the measurement workflows only (backend/app/core/eval_build.py)
    STARKLLM_STATIC_DIR: path.join(dir, 'ui'),
    KB_DATA_DIR: kbDir,
    HOST_KB_PATH: kbDir,
    OLLAMA_BASE_URL: ollamaUrl,
    SECRET_KEY: secret,
    STARKLLM_ENGINE_BUILD: build,
    STARKLLM_PUBLISHED_PORTS: '', // Docker only: without it the engine names the port it listens on itself (app_auth.py)
    // the "fully offline" switch: the engine starts with it on and refuses every connection except to this PC
    STARKLLM_OFFLINE: offline ? '1' : '',
    STARKLLM_KB_SYNC: kbSync || '',
    DEFAULT_TEXT_MODEL: models.text || env.DEFAULT_TEXT_MODEL || 'qwen2.5:7b',
    DEFAULT_VISION_MODEL: models.vision || env.DEFAULT_VISION_MODEL || 'llava',
    DEFAULT_EMBEDDING_MODEL: models.embedding || env.DEFAULT_EMBEDDING_MODEL || 'nomic-embed-text',
    HF_HUB_DISABLE_TELEMETRY: '1',
    DO_NOT_TRACK: '1',
    ORT_DISABLE_TELEMETRY: '1', // onnxruntime (backend/app/core/onnx_quiet.py): set before Python starts
    ANONYMIZED_TELEMETRY: 'False',
    RAGAS_DO_NOT_TRACK: 'true',
    PYTHONUNBUFFERED: '1',
    PYTHONIOENCODING: 'utf-8'
  };
}

let engineProcess = null;
let engineStopFile = null;
// called with the exit code when the engine ends by itself, not stopped by stopNative (engine-watch-core.js)
let onLost = null;
const whenLost = (fn) => { onLost = fn; };

// Every start writes this line first, so the log shows when each run began (and an old error is not read as new).
const START_MARKER = '--- engine start ';

// The lines of the last start only (the whole text if there is no marker yet).
function lastRun(lines) {
  const all = [].concat(lines || []);
  let i = all.length - 1;
  while (i >= 0 && !String(all[i]).startsWith(START_MARKER)) i--;
  return i >= 0 ? all.slice(i + 1) : all;
}

// What comes before the script's path. Windows: the package's python311._pth isolates Python. macOS has no such file:
// no user packages, no working directory on the path, UTF-8 whatever the locale. Not -I: a Python started by
// multiprocessing takes it over, then ignores PYTHONPYCACHEPREFIX and writes its bytecode into the .app.
function pythonArgs(platform = process.platform) {
  return platform === 'darwin' ? ['-s', '-P', '-u', '-X', 'utf8'] : [];
}

// engine-native.log keeps this start and the two before it: what the engine wrote about a document's work is gone
// after a few starts. Returns how many earlier runs stay.
const KEEP_RUNS = 3;
function keepLastRuns(file, keep = KEEP_RUNS) {
  let text;
  try { text = fs.readFileSync(file, 'utf8'); } catch { return 0; } // no log yet
  const starts = [];
  for (let i = text.indexOf(START_MARKER); i !== -1; i = text.indexOf(START_MARKER, i + 1)) {
    if (i === 0 || text[i - 1] === '\n') starts.push(i);
  }
  if (starts.length < keep) return starts.length;   // this start adds one
  try { fs.writeFileSync(file, text.slice(starts[starts.length - (keep - 1)])); } catch { return starts.length; } // not writable
  return keep - 1;
}

// Starts serve_native.py from the package; the engine's output goes to engine-native.log in the user folder.
function startNative(dir, { port, userDir, env, logFile, spawnImpl = spawn, platform = process.platform }) {
  keepLastRuns(logFile);
  const out = fs.openSync(logFile, 'a');
  try { fs.writeSync(out, `${START_MARKER}${new Date().toISOString()} (port ${port})\n`); } catch { /* log not writable */ }
  // Windows has no signal that asks a program to end: the engine ends when this file appears (serve_native.py)
  engineStopFile = platform === 'win32' ? path.join(path.dirname(logFile), 'engine-stop') : null;
  const child = spawnImpl(pythonPath(dir, platform), [...pythonArgs(platform), path.join(dir, 'backend', 'serve_native.py'), '--port', String(port)], {
    cwd: userDir,
    env: engineStopFile ? { ...env, STARKLLM_STOP_FILE: engineStopFile } : env,
    windowsHide: true,
    stdio: ['ignore', out, out],
    ...(platform === 'darwin' ? { detached: true } : {}) // its own process group: stopped as a whole (stopNative)
  });
  engineProcess = child;
  child.on('exit', (code, signal) => {
    if (engineProcess === child) {
      engineProcess = null;
      if (onLost) onLost(code === null ? signal : code);
    }
    try { fs.closeSync(out); } catch { /* already closed */ }
  });
  return child;
}

// The engine runs as a child of the app: it stops when StarkLLM quits (and before an update replaces the files).
// On Windows it waits for taskkill: the installer of an update replaces resources\engine-native and cannot overwrite
// a python.exe that is still running.
function stopNative() {
  const child = engineProcess;
  engineProcess = null;
  if (!child || child.exitCode !== null) return;
  if (process.platform === 'win32') {
    askToStop(child.pid, engineStopFile);
    try {
      execFileSync(system32('taskkill'), ['/pid', String(child.pid), '/t', '/f'], { windowsHide: true, timeout: 15000, stdio: 'ignore' });
    } catch {
      // already gone, or taskkill timed out: nothing more to do here
    }
  } else if (process.platform === 'darwin') stopGroup(child.pid);
  else child.kill();
}

// Windows: asks the engine to end and waits for it (at most 5 s; usually less than one). taskkill alone ended it in the
// middle of saving the search index, which can damage it. What is left after that (OCR, read-aloud) is ended by force.
function askToStop(pid, file, { alive = isAlive, pause = (ms) => Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms), tries = 50 } = {}) {
  if (!file) return false;
  try { fs.writeFileSync(file, ''); } catch { return false; }
  let left = tries;
  while (left > 0 && alive(pid)) { pause(100); left--; }
  try { fs.rmSync(file, { force: true }); } catch { /* the next engine removes it */ }
  return left > 0;
}

function isAlive(pid) {
  try { process.kill(pid, 0); return true; } catch (e) { return e.code === 'EPERM'; }
}

// macOS: ends the engine and the programs it started (OCR, read-aloud), and waits for it like taskkill on Windows: an
// engine that still answers while the app starts again would be taken for the running one. Asked first, forced after 3 s.
function stopGroup(pid, { kill = process.kill, state = processState, pause = (ms) => Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms), tries = 20 } = {}) {
  if (!(Number.isInteger(pid) && pid > 1)) return; // -0 or -1 would signal this app's own group, or every process
  const send = (signal) => { try { kill(-pid, signal); return true; } catch { return false; } };
  if (!send('SIGTERM')) return;
  for (let i = 0; i < tries; i++) {
    const s = state(pid);
    if (!s || s.startsWith('Z')) break; // gone, or ended and not yet collected by Node (which waits here)
    pause(150);
  }
  send('SIGKILL'); // what is left of the group; nothing left: refused, and that is fine
}

// "S", "R+", "Z" ... or '' when there is no such process
function processState(pid) {
  try {
    return String(execFileSync('/bin/ps', ['-o', 'stat=', '-p', String(pid)], { timeout: 3000, stdio: ['ignore', 'pipe', 'ignore'] })).trim();
  } catch {
    return '';
  }
}

// the engine the app started itself, while it runs (engine-trust.js), else null
function runningEngine() {
  return engineProcess && engineProcess.exitCode === null && engineProcess.signalCode === null ? engineProcess : null;
}

// An engine of StarkLLM without Docker that an earlier run left behind (the app ended without stopping it, or an older
// version): the program that listens on 127.0.0.1:<port>, only when its file is the Python of an engine package of this
// installation and it belongs to this Windows user. Returns { pid, file } or null.
const LISTENER_SCRIPT = "$c = Get-NetTCPConnection -State Listen -LocalPort ([int]$env:STARKLLM_PORT) -ErrorAction SilentlyContinue | Where-Object { $_.LocalAddress -eq '127.0.0.1' } | Select-Object -First 1; if ($c) { $p = Get-Process -Id $c.OwningProcess -ErrorAction SilentlyContinue; [string]$c.OwningProcess + '|' + $p.Path }";

async function leftEngine(port, engineDirs, { ps = powershell } = {}) {
  let out = '';
  try {
    out = String(await ps(LISTENER_SCRIPT, { STARKLLM_PORT: String(Number(port)) })).trim();
  } catch {
    return null;
  }
  const m = /^(\d+)\|(.+)$/.exec(out);
  if (!m || Number(m[1]) <= 4) return null;
  const file = path.win32.resolve(m[2]).toLowerCase();
  const ours = engineDirs.filter(Boolean).map((d) => path.win32.resolve(d).toLowerCase() + '\\')
    .some((d) => file.startsWith(d) && file.endsWith('\\runtime\\python.exe'));
  return ours ? { pid: Number(m[1]), file: m[2] } : null;
}

// The same on a Mac: the program that listens on the port belongs to this user and is the Python of an engine package of this
// installation (also of the version before an update: the folders are the same, or folders of versions in engineBase()).
function leftEngineMac(port, engineDirs, { exec = execFileSync, uid = process.getuid ? process.getuid() : -1 } = {}) {
  const ask = (file, args) => String(exec(file, args, { timeout: 5000, stdio: ['ignore', 'pipe', 'ignore'] }));
  try {
    const pid = Number((/^p(\d+)$/m.exec(ask('/usr/sbin/lsof', ['-nP', `-iTCP@127.0.0.1:${Number(port)}`, '-sTCP:LISTEN', '-Fp'])) || [])[1]);
    if (!(pid > 1)) return null;
    const m = /^\s*(\d+)\s+(\/.+?)\s*$/.exec(ask('/bin/ps', ['-o', 'uid=,comm=', '-p', String(pid)]));
    if (!m || Number(m[1]) !== uid) return null;
    const file = path.posix.resolve(m[2]);
    const ours = engineDirs.filter(Boolean).map((d) => path.posix.resolve(d) + '/').some((d) => file.startsWith(d) && /^([^/]+\/)?runtime\//.test(file.slice(d.length)));
    return ours ? { pid, file } : null;
  } catch {
    return null;
  }
}

async function stopLeftEngine(port, engineDirs, { platform = process.platform, ps, exec = execFileSync, uid, stop = stopGroup, log = () => {} } = {}) {
  if (platform !== 'win32' && platform !== 'darwin') return false;
  const left = platform === 'darwin' ? leftEngineMac(port, engineDirs, { exec, ...(uid === undefined ? {} : { uid }) }) : await leftEngine(port, engineDirs, ps ? { ps } : {});
  if (!left) return false;
  try {
    if (platform === 'darwin') stop(left.pid);
    else exec(system32('taskkill'), ['/pid', String(left.pid), '/t', '/f'], { windowsHide: true, timeout: 15000, stdio: 'ignore' });
    log(`stopped the engine an earlier run left behind (${left.file})`);
    return true;
  } catch (e) {
    log(`could not stop the engine an earlier run left behind: ${e.message}`);
    return false;
  }
}

// What the engine's log says about a failed start. Windows refuses to load a program file it does not trust
// (Smart App Control, or another application control rule): Python then reports
//   ImportError: DLL load failed while importing _ext: An Application Control policy has blocked this file.
// in the language of Windows. Returns the blocked package and module ("ctranslate2 / _ext"), or null.
// macOS says so from the dynamic linker: a library with a broken or foreign signature, or one the system policy refuses.
function blockedFile(lines) {
  const text = [].concat(lines || []);
  const hit = text.findIndex((l) => APP_CONTROL.test(l));
  if (hit < 0) return null;
  const mod = (text[hit].match(/importing (\S+?):/) || [])[1];
  let pkg = null;
  for (let i = hit; i >= 0 && !pkg; i--) {
    const m = text[i].match(/site-packages[\\/]([^\\/"]+)[\\/]/);
    if (m) pkg = m[1];
  }
  return [pkg, mod].filter(Boolean).join(' / ') || 'unknown file';
}

module.exports = { EngineMissingError, expectedPackage, START_MARKER, lastRun, keepLastRuns, blockedFile, packageName, packageUrl, unsupportedMac, pythonPath, pythonArgs, engineBase, stopGroup, askToStop, engineMode, readEngineChoice, writeEngineChoice, bundledPackage, sitePackages, missingParts, waitForPackage, missingModule, packageVersion, removeDownloadedPackages, parseSha256, ensurePackage, nativeEnv, startNative, stopNative, whenLost, runningEngine, leftEngine, leftEngineMac, stopLeftEngine, sha256File };
