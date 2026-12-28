// The in-app update on a clean Mac, from inside the app as a user does it (update-test-mac.yml, docs/mac-update-test-plan.md):
// the older version sits in /Applications, a stand-in on this machine plays GitHub, and the app's own questions are
// answered by pressing their buttons. First the cases that must leave the old version working, then the update itself.
//   node mac-update.mjs <folder: old .dmg, new .zip, latest-mac.yml> <from> <to> <out folder> [<Team ID>]
// It changes /Applications, /etc/hosts and the trusted certificates: a throw-away GitHub machine only.
import { spawn, execFileSync } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { userData, engineLog, nativeLog, api, sleep, read, sh, say, fail, must, until, session } from './mac-app.mjs';

if (process.env.GITHUB_ACTIONS !== 'true' || process.platform !== 'darwin') throw new Error('only for a throw-away GitHub Mac');
const [files, from, to, out, team] = process.argv.slice(2);
const APP = '/Applications/StarkLLM.app';
const work = path.join(process.env.RUNNER_TEMP, 'update-test');
const run = (cmd, ...args) => execFileSync(cmd, args, { stdio: ['ignore', 'pipe', 'inherit'], maxBuffer: 64 * 1024 * 1024 }).toString();
const only = (ending) => { const f = fs.readdirSync(files).filter((n) => n.endsWith(ending)); must(f.length === 1, `one ${ending} in ${files}, found ${f.length}`); return path.join(files, f[0]); };
const shot = (name) => sh('/usr/sbin/screencapture', '-x', path.join(out, `${name}.png`));
const versionOf = (app = APP) => sh('/usr/bin/plutil', '-extract', 'CFBundleShortVersionString', 'raw', '-o', '-', path.join(app, 'Contents', 'Info.plist'));
const processes = (part) => sh('/bin/ps', '-axww', '-o', 'pid=,command=').split('\n').map((l) => l.trim()).filter((l) => l.includes(part))
  .map((l) => ({ pid: Number(l.split(' ')[0]), command: l.slice(l.indexOf(' ') + 1) }));
const mainProcess = () => processes('.app/Contents/MacOS/StarkLLM').find((p) => /\/StarkLLM\.app\/Contents\/MacOS\/StarkLLM( |$)/.test(p.command));
const engines = () => processes('serve_native.py');
const json = async (url) => { try { const r = await fetch(api + url, { signal: AbortSignal.timeout(4000) }); return r.ok ? await r.json() : null; } catch { return null; } };

// --- the app's native questions, through the accessibility of macOS -------------------------------------------------
// every button and text of the app's open message box (a sheet of the window, or a window of its own)
const LOOK = `
on run argv
  set wanted to item 1 of argv
  set found to ""
  tell application "System Events"
    if not (exists process "StarkLLM") then return ""
    tell process "StarkLLM"
      set boxes to {}
      repeat with w in windows
        repeat with s in sheets of w
          set end of boxes to contents of s
        end repeat
        if (count of buttons of w) > 0 and (count of static texts of w) > 0 then set end of boxes to contents of w
      end repeat
      repeat with b in boxes
        set texts to ""
        repeat with t in static texts of b
          set texts to texts & (value of t as text) & " / "
        end repeat
        repeat with k in buttons of b
          set label to ""
          try
            set label to (name of k as text)
          end try
          set found to found & "[" & label & "] "
          if wanted is not "" and label is wanted then
            click k
            return "pressed: " & texts
          end if
        end repeat
        set found to found & texts & linefeed
      end repeat
    end tell
  end tell
  return found
end run`;
const ui = (button = '') => { try { return execFileSync('/usr/bin/osascript', ['-e', LOOK, button], { encoding: 'utf8', timeout: 30000, stdio: ['ignore', 'pipe', 'pipe'] }).trim(); } catch (e) { return `error: ${String(e.stderr || e.message).trim()}`; } };

// waits for the box that says `text`, then presses `button`
async function answer(text, button, seconds, name) {
  let last = '';
  await until(`the question "${text}"`, seconds, () => { last = ui(); return last.includes(text); }, 1500).catch((e) => { shot(`${name}-missing`); fail(`${e.message}; on the screen: ${last || 'nothing'}`); });
  await sleep(1000);
  shot(name);
  const did = ui(button);
  must(did.startsWith('pressed: '), `"${button}" could not be pressed: ${did}`);
  say(`  asked: ${last.replace(/\s+/g, ' ').slice(0, 330)}`);
  say(`  pressed: ${button}`);
  return last;
}

// --- GitHub's stand-in ----------------------------------------------------------------------------------------------
const pfx = path.join(work, 'stand-in.pfx');
const inWork = (name) => path.join(work, name);
function trustStandIn() {
  const openssl = (...args) => run('/usr/bin/openssl', ...args);
  fs.writeFileSync(inWork('ca.cnf'), '[req]\ndistinguished_name=dn\nx509_extensions=ext\nprompt=no\n[dn]\nCN=StarkLLM update test (this machine only)\n[ext]\nbasicConstraints=critical,CA:true\nkeyUsage=critical,keyCertSign,cRLSign\nsubjectKeyIdentifier=hash\n');
  fs.writeFileSync(inWork('leaf.cnf'), '[req]\ndistinguished_name=dn\nprompt=no\n[dn]\nCN=github.com\n');
  fs.writeFileSync(inWork('leaf.ext'), 'basicConstraints=critical,CA:false\nkeyUsage=critical,digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\nsubjectAltName=DNS:github.com,DNS:api.github.com\n');
  openssl('req', '-new', '-x509', '-newkey', 'rsa:2048', '-nodes', '-sha256', '-days', '2', '-config', inWork('ca.cnf'), '-keyout', inWork('ca.key'), '-out', inWork('ca.pem'));
  openssl('req', '-new', '-newkey', 'rsa:2048', '-nodes', '-config', inWork('leaf.cnf'), '-keyout', inWork('leaf.key'), '-out', inWork('leaf.csr'));
  openssl('x509', '-req', '-sha256', '-days', '2', '-in', inWork('leaf.csr'), '-CA', inWork('ca.pem'), '-CAkey', inWork('ca.key'), '-CAcreateserial', '-extfile', inWork('leaf.ext'), '-out', inWork('leaf.pem'));
  // the ciphers by name: Node does not read the old ones that LibreSSL takes by itself
  openssl('pkcs12', '-export', '-inkey', inWork('leaf.key'), '-in', inWork('leaf.pem'), '-certfile', inWork('ca.pem'), '-keypbe', 'AES-256-CBC', '-certpbe', 'AES-256-CBC', '-out', pfx, '-passout', 'pass:test');
  run('/usr/bin/sudo', '/usr/bin/security', 'add-trusted-cert', '-d', '-r', 'trustRoot', '-p', 'ssl', '-k', '/Library/Keychains/System.keychain', inWork('ca.pem'));
  execFileSync('/usr/bin/sudo', ['/usr/bin/tee', '-a', '/etc/hosts'], { input: '\n127.0.0.1 api.github.com\n127.0.0.1 github.com\n', stdio: ['pipe', 'ignore', 'inherit'] });
  sh('/usr/bin/sudo', '/usr/bin/dscacheutil', '-flushcache');
  sh('/usr/bin/sudo', '/usr/bin/killall', '-HUP', 'mDNSResponder');
}
let standIn = 0;
async function offer(name, { cut = false } = {}) {
  sh('/usr/bin/sudo', '/usr/bin/pkill', '-f', 'release-stand-in.js');
  const log = path.join(out, `stand-in-${++standIn}-${name}.log`);
  const err = fs.openSync(path.join(out, 'stand-in-errors.txt'), 'a');
  // port 443 on 127.0.0.1 is for the administrator on a Mac; the variables are named because sudo drops them
  spawn('/usr/bin/sudo', ['/usr/bin/env', 'GITHUB_ACTIONS=true', `STAND_IN_PUBLISHED=${new Date(Date.now() - 3 * 86400e3).toISOString()}`, `STAND_IN_CUT=${cut ? 1 : 0}`,
    process.execPath, 'scripts/release/release-stand-in.js', inWork(name), to, pfx, log], { stdio: ['ignore', err, err] });
  await until('the stand-in for GitHub', 60, () => read(log).startsWith('ready'), 300);
  return () => read(log);
}
// a folder with the files of a release; `change` spoils them
function release(name, change = () => {}) {
  const dir = inWork(name);
  fs.mkdirSync(dir, { recursive: true });
  for (const f of [only('.zip'), path.join(files, 'latest-mac.yml')]) fs.copyFileSync(f, path.join(dir, path.basename(f)), fs.constants.COPYFILE_FICLONE);
  fs.writeFileSync(path.join(dir, `StarkLLM-v${to}-mac-arm64.dmg`), 'the update takes the zip'); // a release counts for a Mac only with a dmg
  change(dir, path.join(dir, path.basename(only('.zip'))));
}
const spoilBytes = (dir, zip) => { const f = fs.openSync(zip, 'r+'); fs.writeSync(f, Buffer.alloc(64, 7), 0, 64, Math.floor(fs.statSync(zip).size / 2)); fs.closeSync(f); };
// the new version signed again without a certificate, offered with the right checksum: only macOS can refuse it
function signAdhoc(dir, zip) {
  const app = path.join(inWork('adhoc-app'), 'StarkLLM.app');
  run('/usr/bin/ditto', '-x', '-k', zip, path.dirname(app));
  run('/usr/bin/codesign', '--force', '--deep', '--sign', '-', app);
  fs.rmSync(zip);
  run('/usr/bin/ditto', '-c', '-k', '--keepParent', app, zip);
  fs.rmSync(path.dirname(app), { recursive: true });
  const sum = crypto.createHash('sha512').update(fs.readFileSync(zip)).digest('base64');
  const yml = path.join(dir, 'latest-mac.yml');
  const old = read(yml).match(/url: \S+\.zip\s+sha512: (\S+)\s+size: (\d+)/);
  must(old, 'the zip is not in latest-mac.yml');
  fs.writeFileSync(yml, read(yml).replaceAll(old[1], sum).replace(`size: ${old[2]}`, `size: ${fs.statSync(zip).size}`));
}

// --- the app --------------------------------------------------------------------------------------------------------
async function start(app = APP) {
  const at = read(engineLog()).length;
  run('/usr/bin/open', app); // as the Finder does
  await until('the app runs', 60, mainProcess);
  return () => read(engineLog()).slice(at);
}
const ready = async (version, seconds = 600) => {
  await until(`the engine ${version} answers`, seconds, async () => (await json('/health')) && (await json('/api/v1/version'))?.version === version, 2000);
};
async function quit() {
  const p = mainProcess();
  if (p) process.kill(p.pid, 'SIGTERM');
  await until('the app and its engine end', 40, () => !mainProcess() && !engines().length, 300);
}
async function oldStillWorks(what) {
  await quit();
  await sleep(8000); // whatever macOS would still install after the end of the app
  must(!mainProcess(), `${what}: the app came back by itself`);
  must(versionOf() === from, `${what}: ${versionOf()} is installed now`);
  run('/usr/bin/codesign', '--verify', '--deep', '--strict', APP);
  say(`  ${from} is still installed, its signature is intact`);
}

const results = [];
async function test(name, body) {
  say(`== ${name}`);
  try {
    await body();
    results.push(`PASS  ${name}`);
  } catch (e) {
    results.push(`FAIL  ${name}: ${e.message}`);
    say(`FAILED: ${e.message}`);
    shot(`failed-${results.length}`);
    console.log(read(engineLog()).split('\n').slice(-40).join('\n'));
    sh('/usr/bin/pkill', '-9', '-f', 'StarkLLM.app/Contents');
    await sleep(2000);
  }
  say(results.at(-1));
}

fs.mkdirSync(out, { recursive: true });
fs.mkdirSync(work, { recursive: true });
must(!fs.existsSync(APP), 'StarkLLM is already in Applications');
fs.mkdirSync(userData(), { recursive: true });
fs.writeFileSync(path.join(userData(), 'settings.json'), '{"updateCheck":true}');
const mount = inWork('dmg');
run('/usr/bin/hdiutil', 'attach', '-nobrowse', '-readonly', '-mountpoint', mount, only('.dmg'));
run('/usr/bin/ditto', path.join(mount, 'StarkLLM.app'), APP);
must(versionOf() === from, `the old app says ${versionOf()}`);
trustStandIn();
release('good');
let workspace = '';

await test('first start of the old version, its question, a workspace and a note', async () => {
  await offer('good');
  await start();
  await answer('fully offline', 'Stay online (recommended for the first start)', 90, '0-first-start');
  await ready(from);
  const s = await session();
  workspace = await s.workspace('Update test');
  await s.call('POST', `/api/v1/documents/${workspace}/ingest-note`, { json: { title: 'Letter', content: 'Invoice 4711, payable by 3 January 2027: 128.40 EUR.' } });
  await answer(`StarkLLM ${to} is available.`, 'Later', 120, '1-later');
  await oldStillWorks('"Later"');
});

await test('fully offline: nothing is asked and nothing is loaded', async () => {
  // the app and its engine each keep the switch, and the more private one wins: both go back afterwards
  const state = path.join(userData(), 'privacy.json');
  const both = [state, path.join(userData(), 'data', 'privacy.json')].map((file) => ({ file, before: read(file) }));
  const asked = await offer('good');
  fs.writeFileSync(state, JSON.stringify({ offline: true, asked: true, level: 'offline' }));
  await start();
  await ready(from);
  await sleep(20000);
  must(!ui().includes('is available'), 'an update is offered');
  must(asked().trim() === 'ready', `GitHub was asked: ${asked()}`);
  await oldStillWorks('offline');
  for (const { file, before } of both) if (before) fs.writeFileSync(file, before); else fs.rmSync(file, { force: true }); // an empty file means offline
});

await test('the app runs from the dmg: it says how to move it', async () => {
  const asked = await offer('good');
  await start(path.join(mount, 'StarkLLM.app'));
  await answer('move it to the Applications folder', 'Later', 300, '2-from-dmg');
  must(!/\.zip/.test(asked()), 'the update was loaded');
  await oldStillWorks('from the dmg');
});

await test('the zip is not the one of the release (checksum)', async () => {
  release('changed', spoilBytes);
  await offer('changed');
  await start();
  await answer(`StarkLLM ${to} is available.`, 'Download and install', 300, '3-checksum-offer');
  await answer('The update could not be downloaded.', 'Close', 300, '3-checksum-refused');
  await oldStillWorks('checksum');
  fs.rmSync(inWork('changed'), { recursive: true });
});

await test('the download breaks off half way', async () => {
  const asked = await offer('good', { cut: true });
  await start();
  await answer(`StarkLLM ${to} is available.`, 'Download and install', 300, '4-cut-offer');
  await answer('The update could not be downloaded.', 'Close', 400, '4-cut-refused');
  must(/^cut /m.test(asked()), 'the download was not cut');
  await oldStillWorks('half a download');
});

await test('the new version has another signature (ad-hoc), its checksum is right', async () => {
  release('adhoc', signAdhoc);
  await offer('adhoc');
  await start();
  await answer(`StarkLLM ${to} is available.`, 'Download and install', 300, '5-adhoc-offer');
  await answer('The update could not be installed.', 'Close', 700, '5-adhoc-refused');
  await oldStillWorks('ad-hoc signature');
  fs.rmSync(inWork('adhoc'), { recursive: true });
});

await test(`the update: ${from} -> ${to}`, async () => {
  const copies = () => { try { return fs.readdirSync(path.join(userData(), 'backups')).filter((f) => f.startsWith(`starkllm-${from}-`)); } catch { return []; } };
  const before = new Set(copies());
  const asked = await offer('good');
  await start();
  await answer(`StarkLLM ${to} is available.`, 'Download and install', 300, '6-offer');
  const accepted = Date.now();
  await answer(`StarkLLM ${to} is ready to install.`, 'Restart now', 700, '7-ready');
  say(`  loaded, checked and accepted by macOS in ${Math.round((Date.now() - accepted) / 1000)} s`);
  must(/^200 .*\.zip$/m.test(asked()), 'the zip did not come from the stand-in');
  const old = mainProcess();
  const pressed = Date.now();
  await until('the new version is in place', 300, () => versionOf() === to, 500);
  say(`  replaced after ${Math.round((Date.now() - pressed) / 1000)} s`);
  await until('StarkLLM came back by itself', 180, () => { const p = mainProcess(); return p && (!old || p.pid !== old.pid); }, 500);
  await ready(to);
  say(`  the engine ${to} answers ${Math.round((Date.now() - pressed) / 1000)} s after "Restart now"`);
  await sleep(5000);
  shot('8-after');
  must(engines().length === 1, `engines running: ${engines().length}`);
  must(!/Stay online/.test(ui()), 'the question of the first start came again');
  run('/usr/bin/codesign', '--verify', '--deep', '--strict', APP);
  if (team) {
    console.log(run('/bin/sh', '-c', `spctl --assess --type execute -vv "${APP}" 2>&1; xcrun stapler validate "${APP}" 2>&1`));
    must(run('/bin/sh', '-c', `codesign -dvv "${APP}" 2>&1`).includes(`TeamIdentifier=${team}`), 'another Team ID');
  }
  const s = await session();
  const names = (await s.call('GET', '/api/v1/workspaces/')).map((w) => w.name);
  must(names.includes('Update test'), `the workspace is gone: ${names}`);
  const documents = JSON.stringify(await s.call('GET', `/api/v1/documents/${workspace}`));
  must(documents.includes('Letter'), `the note is gone: ${documents.slice(0, 300)}`);
  const copy = copies().find((f) => !before.has(f));
  must(copy, 'no copy of the database was made before the update');
  must(fs.statSync(path.join(userData(), 'backups', copy)).size > 0, 'the copy of the database is empty');
  say(`  workspace and note are there; copy: ${copy}`);
  await quit();
});

for (const f of [engineLog(), nativeLog()]) if (fs.existsSync(f)) fs.copyFileSync(f, path.join(out, path.basename(f)));
for (const f of ['ShipIt_stderr.log', 'ShipIt_stdout.log']) { const p = path.join(os.homedir(), 'Library', 'Caches', 'com.starkllm.desktop.ShipIt', f); if (fs.existsSync(p)) fs.copyFileSync(p, path.join(out, f)); }
sh('/usr/bin/hdiutil', 'detach', mount, '-force');
const text = results.join('\n');
fs.writeFileSync(path.join(out, 'result.txt'), `${text}\n`);
console.log(`\n${text}`);
process.exit(results.some((r) => r.startsWith('FAIL')) ? 1 : 0);
