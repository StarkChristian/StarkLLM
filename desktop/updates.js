// Tells the user when a newer StarkLLM version is published and, in the installed app, downloads and installs it
// without a new download from the website (electron-updater: only the changed parts of the installer are fetched).
// Nothing is checked before the user agreed once (first start), or when they pick "Check for updates" in the
// tray menu or in Settings > About; nothing is downloaded or installed without their click.
// The portable exe (shipped until 2.0.12) cannot replace itself: it gets the download page, as before.
// STARKLLM_UPDATE_CHECK=0 turns the automatic check off (for administrators and tests).
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const { spawn: nodeSpawn } = require('child_process');
const { t, direction } = require('./i18n');
const { getShared } = require('./netguard');
const { featureOn } = require('./platform-features');
const { pinnedVerifier } = require('./signer-pins');
const macUpdate = require('./mac-update');

const RELEASES_API = 'https://api.github.com/repos/StarkChristian/StarkLLM/releases/latest';
const DOWNLOAD_PAGE = 'https://www.starkllm.com/download';
const FEATURES_TEXT = require('./netguard').FEATURES;

// electron-updater's own way to end a download (builder-util-runtime comes with electron-updater); without it the
// download just goes on
function newCancellation() {
  try {
    const { CancellationToken } = require('builder-util-runtime');
    return new CancellationToken();
  } catch {
    return undefined;
  }
}

// "v2.0.3" or "2.0.3-beta" -> [2, 0, 3]; anything else -> null
function parseVersion(v) {
  const m = String(v || '').trim().match(/^v?(\d+)\.(\d+)\.(\d+)/);
  return m ? m.slice(1, 4).map(Number) : null;
}

// "2.8.1-beta.1" -> ['beta', 1]; a final version ("2.8.1") -> []
function preRelease(v) {
  const m = String(v || '').trim().match(/^v?\d+\.\d+\.\d+-([0-9A-Za-z.-]+)/);
  return m ? m[1].split('.').map((p) => (/^\d+$/.test(p) ? Number(p) : p)) : [];
}

// With the same three numbers a final version is newer than its test builds ("2.8.1" after "2.8.1-beta.1"), and
// "beta.2" is newer than "beta.1" (the SemVer order), so a PC that runs a test build is offered the final version.
// Test builds are named "-beta.N" (owner, 8 Dec 2026; RELEASE_CHECKLIST.md); older ones were "-rcN".
function isNewer(latest, current) {
  const a = parseVersion(latest);
  const b = parseVersion(current);
  if (!a || !b) return false;
  for (let i = 0; i < 3; i++) {
    if (a[i] !== b[i]) return a[i] > b[i];
  }
  const pa = preRelease(latest);
  const pb = preRelease(current);
  if (!pa.length || !pb.length) return !pa.length && pb.length > 0;
  for (let i = 0; i < Math.max(pa.length, pb.length); i++) {
    if (pa[i] === undefined) return false;
    if (pb[i] === undefined) return true;
    if (pa[i] === pb[i]) continue;
    if (typeof pa[i] !== typeof pb[i]) return typeof pa[i] === 'string';
    return pa[i] > pb[i];
  }
  return false;
}

// Windows Smart App Control holds back a new unsigned installer, and the program it installs, for a few hours
// (seen with 2.0.14 and 2.0.15 on 11 Nov 2026: the update needed an admin prompt, then the new StarkLLM.exe was
// blocked for hours). The automatic check therefore offers a release only once it is a day old; "Check for
// updates" in the menu still offers it at once.
const AUTO_MIN_RELEASE_AGE_MS = 24 * 60 * 60 * 1000;

// No endless "Checking..." or "Downloading update: 0 %" (8 Dec 2026, a 2.8.0-rc4 test build: electron-updater failed and
// Settings > About kept both for good). electron-updater's own check gets this long; a download that has not moved for
// this long is ended. Both end with a message, "Try again" and the download page.
const CHECK_TIMEOUT_MS = 60 * 1000;
const DOWNLOAD_STALL_MS = 3 * 60 * 1000;

// promise, or an error after ms (the timer is cleared either way)
function withTimeout(promise, ms, message) {
  let timer;
  const late = new Promise((_, reject) => {
    timer = setTimeout(() => reject(new Error(message)), ms);
  });
  return Promise.race([promise, late]).finally(() => clearTimeout(timer));
}

// What to do with a GitHub "latest release" answer. minAgeMs: offer a release only that long after it was published.
function decide(release, current, settings, { now = Date.now(), minAgeMs = 0 } = {}) {
  if (!release || release.draft || release.prerelease) return { show: false };
  const latest = String(release.tag_name || '').replace(/^v/, '');
  // this PC runs a version that is not released yet (a test build, 2.7.0 rc1 against 2.6.1): nothing to offer, and
  // never the older release (no downgrade; electron-updater keeps allowDowngrade off)
  if (isNewer(current, latest)) return { show: false, latest, ahead: true };
  if (!isNewer(latest, current)) return { show: false, latest };
  if (settings.skipVersion && settings.skipVersion === latest) return { show: false, latest, skipped: true };
  const published = Date.parse(release.published_at || '');
  if (minAgeMs > 0 && Number.isFinite(published) && now - published < minAgeMs) {
    return { show: false, latest, tooNew: true, offerAfter: new Date(published + minAgeMs).toISOString() };
  }
  return { show: true, latest, url: release.html_url || DOWNLOAD_PAGE };
}

// A release may be for Windows only: a Mac is offered one only with its signed disk image.
const hasMacFile = (release) => (release.assets || []).some((a) => String(a && a.name).endsWith('-mac-arm64.dmg'));

const BACKUP_NAME = /^starkllm-.*\.db$/;
const BACKUP_STAMP = /-(\d{4}-\d{2}-\d{2})T(\d{2})-(\d{2})-(\d{2})-(\d{3})Z\.db$/;
const KEEP_BACKUPS = 5;

// When a backup was made: the time in its name ("starkllm-2.9.9-2027-03-01T10-00-00-000Z.db"), else the file's time.
// The names themselves do not sort by time: "starkllm-2.10.0-..." comes before "starkllm-2.9.9-...".
function backupTime(dir, name) {
  const m = name.match(BACKUP_STAMP);
  const stamped = m ? Date.parse(`${m[1]}T${m[2]}:${m[3]}:${m[4]}.${m[5]}Z`) : NaN;
  if (Number.isFinite(stamped)) return stamped;
  try {
    return fs.statSync(path.join(dir, name)).mtimeMs;
  } catch {
    return 0;
  }
}

// Copies the database next to the app data before an update and keeps the newest five copies (by time; the copy just
// made is never removed). { ok: true, file } after a copy, { ok: true, file: null } when there is no database yet
// (nothing to lose), { ok: false, error } when the copy failed: the update must not go on then.
function backupDatabase(userData, version, log = () => {}, { now = new Date() } = {}) {
  const db = path.join(userData, 'data', 'starkllm.db');
  if (!fs.existsSync(db)) return { ok: true, file: null };
  const dir = path.join(userData, 'backups');
  const name = `starkllm-${version}-${now.toISOString().replace(/[:.]/g, '-')}.db`;
  const target = path.join(dir, name);
  try {
    fs.mkdirSync(dir, { recursive: true });
    fs.copyFileSync(db, target);
  } catch (e) {
    log(`database backup before the update failed: ${e.message}`);
    try {
      fs.rmSync(target, { force: true }); // no half copy that looks like a backup
    } catch { /* nothing was written */ }
    return { ok: false, error: e };
  }
  log(`database backed up to ${target}`);
  try {
    const older = fs.readdirSync(dir)
      .filter((f) => BACKUP_NAME.test(f) && f !== name)
      .map((f) => ({ f, at: backupTime(dir, f) }))
      .sort((x, y) => y.at - x.at || (x.f < y.f ? 1 : -1));
    older.slice(KEEP_BACKUPS - 1).forEach(({ f }) => fs.rmSync(path.join(dir, f), { force: true }));
  } catch (e) {
    log(`older database backups could not be removed: ${e.message}`);
  }
  return { ok: true, file: target };
}

// Starts the downloaded installer: { ok: true } once Windows started it, { ok: false, error } when Windows refused.
// Found on a Windows 11 PC with Smart App Control (2.0.14, 11 Nov 2026): a new, unsigned installer is held back for a
// few hours after a release; starting it hung about 10 s and failed with "spawn UNKNOWN". electron-updater then tried
// again through elevate.exe, which showed an admin prompt for an unknown program and still installed nothing (the
// block is not about admin rights). Three hours later the same file started at once. So: no second try with admin
// rights, the app keeps running and says what happened.
function startInstaller(file, args, spawn = nodeSpawn) {
  return new Promise((resolve) => {
    let p;
    try {
      p = spawn(file, args, { detached: true, stdio: 'ignore' });
    } catch (error) {
      resolve({ ok: false, error });
      return;
    }
    p.once('error', (error) => resolve({ ok: false, error }));
    p.once('spawn', () => {
      p.unref();
      resolve({ ok: true, pid: p.pid });
    });
  });
}

// "Restart now" (2.7.2 -> 2.8.0 on a Windows test PC, 8 Dec 2026): the app closed, the silent installer then copied about
// 900 MB for more than two minutes, and nothing was on screen. After 1 min 40 s the user started StarkLLM by hand
// (from the half-replaced files) because it looked as if nothing happened. So StarkLLM leaves a small window behind
// while the installer runs: Windows PowerShell (part of Windows, signed by Microsoft) shows "StarkLLM is being updated"
// with a moving bar, waits until the installer process has ended, then starts the installed StarkLLM.exe unless it
// already runs (the installer's own "--force-run" start worked, or the user started it), and closes when the new
// version has a window (at most a minute). It never starts the app while the installer still runs, and never a second
// one. The installer's own start stays: it is the first choice, the helper only covers a start that did not happen
// (that start goes through an NSIS plugin DLL that Windows can hold back, see build/installer.nsh). It never touches the
// program files while they are copied. Texts and paths go in the environment, never into the
// script; the script is plain, readable text on the command line (-Command: no script file, nothing encoded, the
// execution policy is left as it is). It downloads nothing and writes nothing (no registry, no files).
const RELAUNCH_SCRIPT = [
  "$ErrorActionPreference = 'SilentlyContinue'",
  '$setup = [int]$env:STARKLLM_SETUP_PID',
  '$name = [IO.Path]::GetFileNameWithoutExtension($env:STARKLLM_APP)',
  '$form = $null',
  'try { Add-Type -AssemblyName System.Windows.Forms, System.Drawing; ' +
    '$form = New-Object System.Windows.Forms.Form; $form.Text = $env:STARKLLM_UPDATE_TITLE; ' +
    "$form.FormBorderStyle = 'FixedDialog'; $form.MaximizeBox = $false; $form.MinimizeBox = $false; " +
    "$form.StartPosition = 'CenterScreen'; $form.TopMost = $true; $form.ClientSize = New-Object System.Drawing.Size(460, 130); " +
    "if ($env:STARKLLM_RTL -eq '1') { $form.RightToLeft = 'Yes'; $form.RightToLeftLayout = $true }; " +
    '$label = New-Object System.Windows.Forms.Label; $label.Text = $env:STARKLLM_UPDATE_TEXT; $label.SetBounds(16, 14, 428, 64); ' +
    "$bar = New-Object System.Windows.Forms.ProgressBar; $bar.Style = 'Marquee'; $bar.SetBounds(16, 92, 428, 18); " +
    '$form.Controls.Add($label); $form.Controls.Add($bar); $form.Show() } catch { $form = $null }',
  'function Wait-Tick { try { if ($form -and -not $form.IsDisposed) { [System.Windows.Forms.Application]::DoEvents() } } catch {}; Start-Sleep -Milliseconds 200 }',
  'if ($setup -gt 0) { while (Get-Process -Id $setup) { Wait-Tick } }',
  'for ($i = 0; $i -lt 15; $i++) { Wait-Tick }',
  'if (-not (Get-Process -Name $name)) { Start-Process -FilePath $env:STARKLLM_APP }',
  'for ($i = 0; $i -lt 300; $i++) { if (Get-Process -Name $name | Where-Object { $_.MainWindowHandle -ne 0 }) { break }; Wait-Tick }',
  'try { if ($form -and -not $form.IsDisposed) { $form.Close() } } catch {}'
].join('; ');

function startRelauncher(installerPid, appPath, spawn = nodeSpawn, env = process.env, { title = '', text = '', rtl = false } = {}) {
  return new Promise((resolve) => {
    const shellDir = path.join(env.SystemRoot || env.windir || 'C:\\Windows', 'System32', 'WindowsPowerShell', 'v1.0');
    let p;
    try {
      p = spawn(path.join(shellDir, 'powershell.exe'), ['-NoProfile', '-NonInteractive', '-WindowStyle', 'Hidden', '-Command', RELAUNCH_SCRIPT], {
        detached: true, stdio: 'ignore', windowsHide: true,
        env: { ...env, STARKLLM_SETUP_PID: String(installerPid || 0), STARKLLM_APP: appPath, STARKLLM_UPDATE_TITLE: title, STARKLLM_UPDATE_TEXT: text, STARKLLM_RTL: rtl ? '1' : '0' }
      });
    } catch (error) {
      resolve({ ok: false, error });
      return;
    }
    p.once('error', (error) => resolve({ ok: false, error }));
    p.once('spawn', () => {
      p.unref();
      resolve({ ok: true });
    });
  });
}

/** The file is still one of these (electron-updater checked it after the download, this is right before the start). */
async function sameFile(file, sums) {
  try {
    const hash = crypto.createHash('sha512');
    for await (const part of fs.createReadStream(file)) hash.update(part);
    return sums.includes(hash.digest('base64'));
  } catch {
    return false;
  }
}

// onStatus(status) tells Settings > About what happens (frontend/src/utils/updateStatus.js), also for a check from the
// tray menu: { phase: 'available', version } while the offer waits for the user's answer, { phase: 'downloading',
// percent }, { phase: 'done' } when the download ended without a problem, and { phase: 'error', stage, error } for every
// failure: stage 'check' (only a check the user asked for), 'download' or 'install'. The error is sent before the
// message box opens, so the page never stays on "0 %" while the box waits (2.8.0-rc4, 8 Dec 2026).
function createUpdater({ app, dialog, shell, net, getWindow, autoUpdater = null, log = () => {}, onChange = () => {}, onStatus = () => {},
  spawn = nodeSpawn, quit = () => app.quit(), guard = getShared(), platform = process.platform, cancellation = newCancellation,
  checkTimeoutMs = CHECK_TIMEOUT_MS, stallMs = DOWNLOAD_STALL_MS, appPath = process.execPath,
  updatesOn = featureOn('appUpdates', platform), nativeUpdater = null, canReplace = macUpdate.canReplace, stageTimeoutMs = macUpdate.STAGE_TIMEOUT_MS }) {
  const mac = platform === 'darwin';
  // Where the app does not replace itself yet (a Mac, docs/mac-update-design.md), it still tells the user about a newer
  // version and opens the download page; it loads and starts nothing. Only a release that holds a file for the Mac counts.
  let staged = ''; // Mac: the version macOS has accepted; it is installed at the next quit
  let handed = ''; // Mac: the version last given to macOS
  let staging = false; // Mac: stage() waits for the answer
  // Only the installed app can replace itself; the portable exe and runs from source cannot.
  const selfUpdate = Boolean(autoUpdater && app.isPackaged && !process.env.PORTABLE_EXECUTABLE_DIR && updatesOn);
  if (selfUpdate) {
    autoUpdater.autoDownload = false;
    // Windows: besides the publisher name, the update must be signed with one of the known keys (signer-pins.js)
    if (platform === 'win32' && typeof autoUpdater.verifyUpdateCodeSignature === 'function') {
      autoUpdater.verifyUpdateCodeSignature = pinnedVerifier(autoUpdater.verifyUpdateCodeSignature, { log });
    }
    // StarkLLM starts the installer itself (installNow, installOnQuit), so a refused start never ends in elevate.exe
    autoUpdater.autoInstallOnAppQuit = false;
    // Only final releases, the same ones our own check offers (decide). electron-updater turns allowPrerelease on by
    // itself when the running version has a pre-release label; its GitHub provider then accepts only releases of the
    // same label, or "alpha"/"beta". A "2.8.0-rc4" test build found no release at all ("No published versions on
    // GitHub", 8 Dec 2026) although 2.8.0 was out. Off, the provider asks for the latest final release (latest.yml):
    // 2.8.0 is newer than 2.8.0-rc4 or 2.8.1-beta.1 in SemVer, so test builds of any label update to the final version.
    autoUpdater.allowPrerelease = false;
    autoUpdater.logger = { info: (m) => log(`updater: ${m}`), warn: (m) => log(`updater: ${m}`), error: (m) => log(`updater error: ${m}`), debug: () => {} };
  }
  let busy = false;
  // #574: the engine did not start. An update is often the cure then, so the start check offers a new version at once
  // (not after AUTO_MIN_RELEASE_AGE_MS); a skipped version stays skipped.
  let stuck = false;
  let startCheck = null; // the start check while it runs
  let heldBack = false; // the start check found a version that was too new to offer
  let pending = null; // the downloaded update that is not installed yet: { latest, current }
  const file = () => path.join(app.getPath('userData'), 'settings.json');

  function readSettings() {
    try {
      return JSON.parse(fs.readFileSync(file(), 'utf8')) || {};
    } catch {
      return {};
    }
  }

  function writeSettings(patch) {
    const s = { ...readSettings(), ...patch };
    try {
      fs.mkdirSync(path.dirname(file()), { recursive: true });
      fs.writeFileSync(file(), JSON.stringify(s, null, 2));
    } catch (e) {
      log(`could not save settings: ${e.message}`);
    }
    return s;
  }

  const parent = () => {
    const w = getWindow();
    return w && !w.isDestroyed() ? w : undefined;
  };

  async function fetchLatest() {
    // announced to the network layer: recorded, and refused while the app is fully offline
    const res = await guard.wrapFetch((u, o) => net.fetch(u, o), 'update_check', FEATURES_TEXT.update_check)(RELEASES_API, {
      headers: { Accept: 'application/vnd.github+json', 'User-Agent': `StarkLLM-Desktop/${app.getVersion()}` },
      signal: AbortSignal.timeout(10000)
    });
    if (!res.ok) throw new Error(`GitHub answered ${res.status}`);
    return res.json();
  }

  // manual: the user asked (tray menu or Settings > About): a new version is offered at once, without the minimum age.
  // inPage: asked in Settings > About, which shows "up to date" or why the check failed itself; only the tray menu
  // gets those as a message box (2.5.0 acceptance test: a hidden "newest version" box stayed behind the window).
  async function check({ manual = false, inPage = false } = {}) {
    const tell = manual && !inPage;
    if (guard.isOffline()) {
      log('update check skipped: the app is fully offline');
      if (tell) {
        // not awaited: the check returns at once instead of waiting until the message box is closed
        dialog.showMessageBox(parent(), { type: 'info', title: 'StarkLLM', message: t('StarkLLM is fully offline.'), detail: t('It does not look for updates. Turn off "Fully offline" in Settings > Privacy and permissions to check for a new version.') }).catch(() => {});
      }
      return { error: 'offline', stage: 'check' };
    }
    let release;
    try {
      release = await fetchLatest();
    } catch (e) {
      log(`update check failed: ${e.message}`);
      if (manual) onStatus({ phase: 'error', stage: 'check', error: e.message });
      if (tell) {
        const { response } = await dialog.showMessageBox(parent(), {
          type: 'warning', title: 'StarkLLM', message: t('Could not check for updates.'),
          detail: t('{error}\n\nYou can also look at {page}.', { error: e.message, page: DOWNLOAD_PAGE }),
          buttons: [t('Try again'), t('Open download page'), t('Close')], defaultId: 0, cancelId: 2
        }).catch(() => ({ response: 2 }));
        if (response === 0) return check({ manual, inPage });
        if (response === 1) shell.openExternal(DOWNLOAD_PAGE);
      }
      return { error: e.message, stage: 'check' };
    }
    const current = app.getVersion();
    const d = decide(release, current, manual ? {} : readSettings(), { minAgeMs: manual || stuck ? 0 : AUTO_MIN_RELEASE_AGE_MS });
    log(`update check: current ${current}, latest ${d.latest || '?'}${d.show ? ' (newer)' : ''}${d.ahead ? ' (this version is newer than the latest release: nothing to offer)' : ''}${d.tooNew ? ` (published less than a day ago, offered after ${d.offerAfter})` : ''}`);
    if (d.show && mac && !hasMacFile(release)) {
      const note = t('There are no StarkLLM updates for Mac yet.');
      log(`${d.latest} has no file for the Mac: nothing to offer`);
      if (tell) dialog.showMessageBox(parent(), { type: 'info', title: 'StarkLLM', message: note }).catch(() => {});
      return { show: false, latest: d.latest, note };
    }
    if (!d.show) {
      if (tell) dialog.showMessageBox(parent(), { type: 'info', title: 'StarkLLM', message: t('StarkLLM {version} is the newest version.', { version: current }) }).catch(() => {});
      return d;
    }
    if (selfUpdate) return offerSelfUpdate(d, current);
    onStatus({ phase: 'available', version: d.latest });
    const { response } = await dialog.showMessageBox(parent(), {
      type: 'info',
      title: t('StarkLLM update'),
      message: t('StarkLLM {version} is available.', { version: d.latest }),
      detail: t('You have version {current}. Download the new version and install it over this one; your chats and documents stay.', { current }),
      buttons: [t('Open download page'), t('Later'), t('Skip this version')],
      defaultId: 0,
      cancelId: 1
    });
    onStatus({ phase: 'done' });
    if (response === 0) shell.openExternal(DOWNLOAD_PAGE);
    if (response === 2) writeSettings({ skipVersion: d.latest });
    return d;
  }

  // Installed app: download in the background (progress on the taskbar button), then restart to install. Every failure
  // goes to the page (onStatus 'error') and to a message box with "Try again" and the download page.
  async function offerSelfUpdate(d, current) {
    if (busy) return { ...d, busy: true };
    if (mac && staged === d.latest) return askMacRestart(d);
    if (mac && !canReplace(appPath)) return offerMove(d);
    busy = true;
    try {
      onStatus({ phase: 'available', version: d.latest });
      const { response } = await dialog.showMessageBox(parent(), {
        type: 'info',
        title: t('StarkLLM update'),
        message: t('StarkLLM {version} is available.', { version: d.latest }),
        detail: t('You have version {current}. StarkLLM can download and install it now; you can keep working while it downloads. Your chats and documents stay, and the database is backed up first.', { current }),
        buttons: [t('Download and install'), t('Later'), t('Skip this version')],
        defaultId: 0,
        cancelId: 1
      });
      if (response === 2) writeSettings({ skipVersion: d.latest });
      if (response !== 0) {
        onStatus({ phase: 'done' });
        return d;
      }
      for (;;) {
        const got = await download(current);
        if (got.ok) break;
        // ended by the user's own switch: nothing to ask, and no page to open
        if (got.cut) return { ...d, error: got.error.message, stage: 'download' };
        onStatus({ phase: 'error', stage: 'download', error: got.error.message });
        const { response: r } = await dialog.showMessageBox(parent(), {
          type: 'warning', title: t('StarkLLM update'), message: t('The update could not be downloaded.'),
          detail: t('{error}\n\nYou can install it from the download page instead.', { error: got.error.message }),
          buttons: [t('Try again'), t('Open download page'), t('Close')], defaultId: 0, cancelId: 2
        });
        if (r === 1) shell.openExternal(DOWNLOAD_PAGE);
        if (r !== 0) return { ...d, error: got.error.message, stage: 'download' };
        log('download of the update tried again');
      }
    } finally {
      busy = false;
    }
    log(`update ${d.latest} downloaded`);
    // the database is copied before anything is installed; without the copy the update stops here and the user is told
    for (;;) {
      const backup = backupDatabase(app.getPath('userData'), current, log);
      if (backup.ok) break;
      onStatus({ phase: 'error', stage: 'install', error: backup.error.message });
      const { response: again } = await dialog.showMessageBox(parent(), {
        type: 'warning', title: t('StarkLLM update'), message: t('The database could not be backed up, so the update was not installed.'),
        detail: t('{error}\n\nStarkLLM keeps running with version {current}; your chats and documents are unchanged. Make sure there is enough free disk space, then try again with "Check for updates".', { error: backup.error.message, current }),
        buttons: [t('OK'), t('Try again')], defaultId: 0, cancelId: 0
      });
      if (again !== 1) return { ...d, downloaded: true, backupFailed: true, error: backup.error.message, stage: 'install' };
    }
    if (mac) return stageOnMac(d);
    const restart = await askRestart(d);
    pending = { latest: d.latest, current };
    if (restart !== 0) return { ...d, downloaded: true };
    for (;;) {
      const started = await runInstaller(true);
      if (started.ok) {
        pending = null;
        quit();
        return { ...d, downloaded: true, installing: true };
      }
      onStatus({ phase: 'error', stage: 'install', error: started.error.message });
      if (!(await showBlocked(d.latest, current))) return { ...d, downloaded: true, blocked: true, error: started.error.message, stage: 'install' };
      log('start of the installer tried again');
    }
  }

  const askRestart = async (d) => (await dialog.showMessageBox(parent(), {
    type: 'info', title: t('StarkLLM update'), message: t('StarkLLM {version} is ready to install.', { version: d.latest }),
    detail: t('Restart now to install it, or it is installed when you quit StarkLLM. The first start after the update prepares the new engine (a few minutes).'),
    buttons: [t('Restart now'), t('When I quit')], defaultId: 0, cancelId: 1
  })).response;

  // Mac, after the download and the copy of the database: macOS checks and accepts the new version while StarkLLM still
  // runs, so a refusal is told here and the old version stays. Then it is installed at the next quit, now or later.
  async function stageOnMac(d) {
    busy = true;
    try {
      while (staged !== d.latest) {
        try {
          handed = d.latest;
          staging = true;
          await macUpdate.stage(nativeUpdater, stageTimeoutMs).finally(() => { staging = false; });
          staged = d.latest;
        } catch (error) {
          log(`macOS did not accept the update: ${error.message}`);
          onStatus({ phase: 'error', stage: 'install', error: error.message });
          const { response } = await dialog.showMessageBox(parent(), {
            type: 'warning', title: t('StarkLLM update'), message: t('The update could not be installed.'),
            detail: t('{error}\n\nYou can install it from the download page instead.', { error: error.message }),
            buttons: [t('Try again'), t('Open download page'), t('Close')], defaultId: 0, cancelId: 2
          });
          if (response === 1) shell.openExternal(DOWNLOAD_PAGE);
          // accepted while the box was open (lateAccept): then it is not a failure any more, whatever was chosen
          if (response !== 0 && staged !== d.latest) return { ...d, downloaded: true, error: error.message, stage: 'install' };
        }
      }
    } finally {
      busy = false;
    }
    log(`macOS accepted update ${d.latest}; it is installed when StarkLLM ends`);
    return askMacRestart(d);
  }

  // macOS can still accept a version after the time limit, when the user was already told that it failed. It is then
  // installed at the next quit, so the user is told that too, with the same question as after a normal update.
  function lateAccept() {
    if (staging || !handed || staged === handed) return;
    staged = handed;
    log(`macOS accepted update ${staged} late, after it was reported as failed; it is installed when StarkLLM ends`);
    onStatus({ phase: 'done' });
    if (!busy) askMacRestart({ latest: staged }).catch((e) => log(`update: ${e.message}`)); // else stageOnMac goes on to it
  }
  if (nativeUpdater) nativeUpdater.on('update-downloaded', lateAccept);

  async function askMacRestart(d) {
    if ((await askRestart(d)) !== 0) return { ...d, downloaded: true };
    autoUpdater.quitAndInstall();
    return { ...d, downloaded: true, installing: true };
  }

  // Mac: StarkLLM runs where it cannot be replaced (mac-update.js, canReplace)
  async function offerMove(d) {
    onStatus({ phase: 'available', version: d.latest });
    const { response } = await dialog.showMessageBox(parent(), {
      type: 'info', title: t('StarkLLM update'), message: t('StarkLLM {version} is available.', { version: d.latest }),
      detail: t('StarkLLM cannot replace itself where it is now. Quit it, move it to the Applications folder, open it there and look for updates again. Your chats and documents stay.'),
      buttons: [t('Open download page'), t('Later'), t('Skip this version')], defaultId: 1, cancelId: 1
    });
    onStatus({ phase: 'done' });
    if (response === 0) shell.openExternal(DOWNLOAD_PAGE);
    if (response === 2) writeSettings({ skipVersion: d.latest });
    return { ...d, mustMove: true };
  }

  // One check and download through electron-updater: { ok: true }, or { ok: false, error, cut } (cut: the user's own
  // privacy switch ended it). Neither step can hang: the check has checkTimeoutMs, the download ends when no data came
  // for stallMs.
  async function download(current) {
    let last = Date.now();
    let percent = -1;
    const onProgress = (p) => {
      const w = parent();
      if (w) w.setProgressBar(Math.max(0, Math.min(1, (p.percent || 0) / 100)));
      last = Date.now();
      const now = Math.round(p.percent || 0);
      if (now !== percent) onStatus({ phase: 'downloading', percent: now });
      percent = now;
    };
    onStatus({ phase: 'downloading', percent: 0 });
    autoUpdater.on('download-progress', onProgress);
    let announced = null;
    let watch = null;
    let failed = false;
    try {
      // electron-updater makes its own requests: announce them (recorded; refused while fully offline)
      announced = guard.begin('update_download', 'https://github.com/StarkChristian/StarkLLM/releases', FEATURES_TEXT.update_download);
      const info = await withTimeout(autoUpdater.checkForUpdates(), checkTimeoutMs, `no answer from GitHub within ${Math.round(checkTimeoutMs / 1000)} seconds`);
      if (!info || !info.updateInfo || !isNewer(info.updateInfo.version, current)) throw new Error('the release has no update files for this app');
      const token = cancellation();
      if (announced.signal) {
        if (announced.signal.aborted) throw announced.signal.reason;
        if (token) announced.signal.addEventListener('abort', () => token.cancel(), { once: true }); // the switch closed
      }
      last = Date.now();
      const stalled = new Promise((_, reject) => {
        watch = setInterval(() => {
          if (Date.now() - last < stallMs) return;
          if (token) token.cancel();
          reject(new Error(`the download stopped: no data for ${Math.round(stallMs / 1000)} seconds`));
        }, Math.max(10, Math.min(stallMs / 4, 10000)));
      });
      await Promise.race([autoUpdater.downloadUpdate(token), stalled]);
      sums = ((info.updateInfo.files || []).map((f) => f && f.sha512).concat(info.updateInfo.sha512)).filter(Boolean);
      announced.finish({ status: 200 });
      return { ok: true };
    } catch (e) {
      const error = e instanceof Error ? e : new Error(String(e));
      if (announced) announced.fail(error);
      log(`self-update failed: ${error.message}`);
      const cut = Boolean(announced && announced.signal && announced.signal.aborted);
      failed = !cut; // the caller tells the page (onStatus 'error') before its message box
      return { ok: false, error, cut };
    } finally {
      clearInterval(watch);
      autoUpdater.removeListener('download-progress', onProgress);
      const w = parent();
      if (w) w.setProgressBar(-1);
      if (!failed) onStatus({ phase: 'done' });
    }
  }

  let sums = []; // SHA-512 (base64) of the installer, from the release's signed-over update file

  // runAfter: start StarkLLM again when the installer is done ("Restart now"); not when the user quit the app.
  async function runInstaller(runAfter) {
    const file = autoUpdater.installerPath;
    if (!file) return { ok: false, error: new Error('the downloaded installer is missing') };
    if (sums.length && !(await sameFile(file, sums))) {
      log('the installer is not the file that was downloaded; not started');
      return { ok: false, error: new Error('the installer was changed after the download') };
    }
    const args = ['--updated', '/S', ...(runAfter ? ['--force-run'] : [])];
    log(`starting the installer: ${file} ${args.join(' ')}`);
    const r = await startInstaller(file, args, spawn);
    if (!r.ok) log(`Windows did not start the installer (${r.error.code || 'no code'}: ${r.error.message}); not retried with admin rights`);
    if (r.ok && runAfter && platform === 'win32') {
      const helper = await startRelauncher(r.pid, appPath, spawn, process.env, {
        title: t('StarkLLM is being updated'),
        text: t('The new version is being installed. This takes about 2 to 3 minutes. StarkLLM opens by itself when it is done; please do not start it yourself.'),
        rtl: direction() === 'rtl'
      });
      log(helper.ok ? 'update window shown; StarkLLM starts again when the installer has ended' : `the helper that starts StarkLLM again did not start: ${helper.error.message}`);
    }
    return r;
  }

  // true: the user wants another start now ("Try again")
  async function showBlocked(latest, current) {
    const { response } = await dialog.showMessageBox(parent(), {
      type: 'warning',
      title: t('StarkLLM update'),
      message: t('Windows has not started the StarkLLM {version} installer yet.', { version: latest }),
      detail: t('Windows checks a new program before it lets it run (Smart App Control, or your antivirus program). This can hold back a new version for a while after its release.\n\nStarkLLM keeps running with version {current}; nothing was changed. StarkLLM tries again when you quit it, or try it later with "Check for updates" (the update is already downloaded).', { current }),
      buttons: [t('OK'), t('Open download page'), t('Try again')],
      defaultId: 0,
      cancelId: 0
    });
    if (response === 1) shell.openExternal(DOWNLOAD_PAGE);
    return response === 2; // "Try again"
  }

  // "When I quit", and after a refused start: start the installer while the app closes. If Windows refuses again, the
  // next start offers the update again (the file is already downloaded); there is no window left for a message.
  function installOnQuit() {
    if (!pending || !selfUpdate || mac) return; // a Mac installs the accepted version by itself
    pending = null;
    runInstaller(false).catch((e) => log(`installer on quit: ${e.message}`));
  }

  const autoOff = () => process.env.STARKLLM_UPDATE_CHECK === '0' || guard.isOffline();

  // The automatic check; once more at once when the engine failed while a version was held back as too new.
  async function autoCheck() {
    let d = await check();
    heldBack = Boolean(d && d.tooNew);
    if (heldBack && stuck) d = await check();
    heldBack = Boolean(d && d.tooNew);
    return d;
  }

  // On every start: ask once whether checking is OK, then check if the user agreed.
  function onStart() {
    if (!startCheck) startCheck = startFirst().finally(() => { startCheck = null; });
    return startCheck;
  }

  async function startFirst() {
    if (autoOff()) return;
    let s = readSettings();
    if (typeof s.updateCheck !== 'boolean') {
      const { response } = await dialog.showMessageBox(parent(), {
        type: 'question',
        title: 'StarkLLM',
        message: t('Check for new StarkLLM versions when the app starts?'),
        detail: t('StarkLLM then asks GitHub for the newest version number. No documents, chats or usage data are sent. You can change this in the tray menu.'),
        buttons: [t('Check for updates'), t("Don't check")],
        defaultId: 0,
        cancelId: 1
      });
      s = writeSettings({ updateCheck: response === 0 });
      log(`update check ${s.updateCheck ? 'allowed' : 'declined'} by the user`);
      onChange();
    }
    if (s.updateCheck) return autoCheck();
  }

  // The engine-problem page is shown (#574, Topol: no update offer on that page). The start check now offers a new
  // version without waiting a day; if it already ran and held one back, it runs again. Asks nothing new: without the
  // user's yes to update checks nothing is sent.
  async function engineProblem() {
    if (stuck) return;
    stuck = true;
    if (startCheck || !heldBack || autoOff() || readSettings().updateCheck !== true) return;
    await autoCheck();
  }

  return {
    available: true, // the menu entries; every system is told about new versions
    onStart,
    engineProblem,
    check,
    installOnQuit,
    isEnabled: () => readSettings().updateCheck === true,
    setEnabled: (on) => writeSettings({ updateCheck: !!on })
  };
}

module.exports = { createUpdater, startInstaller, startRelauncher, RELAUNCH_SCRIPT, parseVersion, isNewer, decide, hasMacFile, backupDatabase, withTimeout, RELEASES_API, DOWNLOAD_PAGE, AUTO_MIN_RELEASE_AGE_MS, CHECK_TIMEOUT_MS, DOWNLOAD_STALL_MS };
