// Automatic encrypted backup (docs/encryption-design.md, "Scheduled backup").
//
// The desktop app drives it, not the engine, because the engine may run in a container that cannot see the user's
// folders (a USB drive, a NAS share, OneDrive). Every run:
//   1. checks the folder (exists, can be written to),
//   2. asks the engine for a backup (it is tested inside the engine by restoring it into a temporary folder),
//   3. saves it into the folder under a temporary name and renames it when complete,
//   4. sends the saved copy back to the engine for a second restore test (the folder or drive may be faulty),
//   5. only then removes the oldest copies beyond "keep". Only files that this program named
//      (starkllm-YYYY-MM-DD_HH-MM[-n][-no-index].starkbackup) are ever removed; everything else in the folder is left alone.
// "-no-index" in the name: made without the damaged search index, so without the saved memories. While there are only such
// copies among the newest, the newest complete one stays as well, beyond "keep" (see prune()).
// The backup passphrase is kept wrapped by the Windows key store (the same KeyStore as the data key), never in plain text.
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const { pipeline } = require('stream/promises');
const { Readable } = require('stream');
const { cloudSync } = require('./cloud-folder');
const { t } = require('./i18n');

const MIN_PASSPHRASE = 12;
const BACKUP_NAME = /^starkllm-\d{4}-\d{2}-\d{2}_\d{2}-\d{2}(-\d+)?(-no-index)?\.starkbackup$/;
const NO_INDEX = '-no-index';            // the engine gives a backup saved by hand the same mark (backend/app/api/backup.py)
const MAGIC = 'SLLMBKP';                 // the first bytes of every encrypted backup
const CANNOT_WRITE = ['EACCES', 'EPERM', 'EROFS', 'EBUSY', 'ENOENT', 'ENOTDIR', 'EIO'];
const HOUR = 3600 * 1000;
const RETRY_AFTER_FAILURE_MS = 6 * HOUR;
const DEFAULTS = { enabled: false, folder: '', keep: 4, intervalDays: 7 };

class BackupError extends Error {
  constructor(code, message, engineCode = null) {
    super(message);
    this.code = code;
    this.engineCode = engineCode;      // what the engine itself answered
  }
}

// The engine looked at the saved copy and it is bad. Any other answer of the test (the engine was restarted, the token
// is old, the disk of the test is full) says nothing about the copy.
const BAD_COPY = ['damaged', 'mismatch', 'wrong_passphrase', 'not_a_backup'];

// Getters: the text is looked up in the language of the app each time it is read (desktop/locales/<code>.json).
const MESSAGES = {
  get 'no-folder'() { return t('Choose a folder for the backups first.'); },
  get 'folder-missing'() { return t('The backup folder cannot be found. Is the USB drive or network folder connected?'); },
  get 'folder-not-writable'() { return t('StarkLLM cannot write into the backup folder. Choose another folder or check its permissions.'); },
  get 'disk-full'() { return t('There is not enough free space in the backup folder.'); },
  get 'weak-passphrase'() { return t('Use a passphrase of at least 12 characters.'); },
  get 'no-passphrase'() { return t('The backup passphrase is not available on this computer. Enter it again in Settings.'); },
  get 'engine-not-ready'() { return t('StarkLLM is not ready yet. The backup will be tried again later.'); },
  get busy() { return t('Documents are still being processed. The backup will be tried again later.'); },
  get index_busy() { return t('The search index is in use right now. The backup will be tried again later.'); },
  get index_not_whole() { return t('The search index seems to be damaged, so no backup was made. Please close StarkLLM completely and open it again: it then checks and repairs the search index. After that, make the backup again.'); },
  get index_left_out() { return t('The search index is damaged and could not be repaired, so this backup was made without it. All documents, chats and settings are in it; saved memories are not. To get a working search index again, restore this backup (Settings > Backup & Restore): StarkLLM then reads all documents again, which can take a while.'); },
  get locked() { return t('StarkLLM is locked. Unlock it in Settings > Protection; the backup will be tried again later.'); },
  get 'copy-failed'() { return t('The backup copy in the folder did not pass the restore test. The drive or folder may be faulty; older copies were kept.'); },
  get 'copy-not-tested'() { return t('The backup was saved, but StarkLLM could not test the saved copy yet. The copy is kept and tested later.'); },
  get failed() { return t('The backup could not be made.'); }
};

const pad = (n) => String(n).padStart(2, '0');
function stamp(date) {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}_${pad(date.getHours())}-${pad(date.getMinutes())}`;
}

class BackupScheduler {
  // dir: where config and the wrapped passphrase live. keyStore: see data-key.js. getApi() -> { url, token } | null (or a promise of it).
  constructor({ dir, keyStore, getApi, fetchImpl = fetch, now = () => Date.now(), notify = () => {}, log = () => {}, fsImpl = fs }) {
    Object.assign(this, { dir, keyStore, getApi, fetchImpl, now, notify, log, fs: fsImpl });
    this.running = false;
    this.settingsChanged = 0;          // counts configure() and disable(), so a running backup notices
  }

  file(name) {
    return path.join(this.dir, name);
  }

  load() {
    try {
      return { ...DEFAULTS, ...JSON.parse(this.fs.readFileSync(this.file('backup-schedule.json'), 'utf8')) };
    } catch {
      return { ...DEFAULTS };
    }
  }

  save(cfg) {
    this.fs.mkdirSync(this.dir, { recursive: true });
    const tmp = this.file('backup-schedule.json.tmp');
    this.fs.writeFileSync(tmp, JSON.stringify(cfg, null, 2), { mode: 0o600 });
    this.fs.renameSync(tmp, this.file('backup-schedule.json'));
  }

  async passphrase() {
    try {
      return (await this.keyStore.unwrap(this.fs.readFileSync(this.file('backup-passphrase.wrapped')))).toString('utf8');
    } catch {
      return null;
    }
  }

  // What the Settings page shows.
  status() {
    const c = this.load();
    return {
      enabled: c.enabled, folder: c.folder, keep: c.keep, intervalDays: c.intervalDays,
      cloud: c.folder ? cloudSync(c.folder) : null,
      hasPassphrase: this.fs.existsSync(this.file('backup-passphrase.wrapped')),
      keyStoreAvailable: this.keyStore.isAvailable(),
      running: this.running,
      lastSuccess: c.lastSuccess || null, lastFile: c.lastFile || null, lastReport: c.lastReport || null,
      lastError: c.lastError || null, lastAttempt: c.lastAttempt || null, nextDue: this.nextDue(c)
    };
  }

  nextDue(c = this.load()) {
    if (!c.enabled) return null;
    const base = c.lastSuccess ? c.lastSuccess + c.intervalDays * 24 * HOUR : 0;
    const retry = c.lastError && c.nextTry ? c.nextTry : 0;
    return Math.max(base, retry) || this.now();
  }

  async configure({ folder, keep, intervalDays, passphrase }) {
    const c = this.load();
    if (folder !== undefined) {
      if (!folder) throw new BackupError('no-folder', MESSAGES['no-folder']);
      c.folder = folder;
    }
    if (keep !== undefined) c.keep = Math.max(1, Math.min(52, Math.floor(Number(keep)) || DEFAULTS.keep));
    if (intervalDays !== undefined) c.intervalDays = Math.max(1, Math.min(90, Math.floor(Number(intervalDays)) || DEFAULTS.intervalDays));
    if (!c.folder) throw new BackupError('no-folder', MESSAGES['no-folder']);   // check everything before storing anything
    if (passphrase) {
      if (String(passphrase).length < MIN_PASSPHRASE) throw new BackupError('weak-passphrase', MESSAGES['weak-passphrase']);
      if (!this.keyStore.isAvailable()) throw new BackupError('no-key-store', 'This computer has no safe place for the passphrase (the Windows key store is not available).');
      const wrapped = await this.keyStore.wrap(Buffer.from(String(passphrase), 'utf8'));
      this.fs.mkdirSync(this.dir, { recursive: true });
      this.fs.writeFileSync(this.file('backup-passphrase.wrapped'), wrapped, { mode: 0o600 });
    }
    if ((await this.passphrase()) == null) throw new BackupError('no-passphrase', MESSAGES['no-passphrase']);
    this.settingsChanged += 1;
    c.enabled = true;
    c.lastError = null;
    c.nextTry = 0;
    this.save(c);
    return this.status();
  }

  disable({ forgetPassphrase = true } = {}) {
    const c = this.load();
    this.settingsChanged += 1;
    c.enabled = false;
    this.save(c);
    if (forgetPassphrase) {
      try {
        this.fs.unlinkSync(this.file('backup-passphrase.wrapped'));
      } catch {
        // not there
      }
    }
    return this.status();
  }

  // Called at start and then every half hour or so: runs a backup when one is due.
  async tick() {
    const c = this.load();
    if (!c.enabled || this.running || this.now() < this.nextDue(c)) return null;
    return this.runNow({ scheduled: true });
  }

  // What a run found out. The settings are read again first: the user may have changed them, or switched the backup
  // off, while it ran; only the fields of the run itself are written.
  record(fields) {
    this.save({ ...this.load(), ...fields });
  }

  // scheduled: a saved copy that could not be tested the last time is tested now; if it is good, that was the backup.
  async runNow({ scheduled = false } = {}) {
    if (this.running) return { ok: false, code: 'running', message: 'A backup is already running.' };
    this.running = true;
    const c = this.load();
    const settings = this.settingsChanged;
    const attempt = this.now();
    try {
      const tested = scheduled ? await this.testEarlierCopy(c) : null;
      const result = tested || await this.backup(c);
      this.record({ lastSuccess: attempt, lastAttempt: attempt, lastError: null, nextTry: 0, lastFile: result.file, lastReport: result.report });
      this.log(`backup: ${result.file} saved and tested`);
      if (result.report && result.report.index_left_out) this.notify(t('StarkLLM backup'), MESSAGES.index_left_out);
      return { ok: true, ...result };
    } catch (e) {
      const code = e.code || 'failed';
      const message = e instanceof BackupError ? e.message : `${MESSAGES.failed} (${e.message})`;
      if (settings !== this.settingsChanged) this.record({ lastAttempt: attempt });   // about settings that are no longer used
      else this.record({ lastAttempt: attempt, lastError: { code, message, at: attempt }, nextTry: attempt + (['folder-missing', 'copy-not-tested'].includes(code) ? HOUR : RETRY_AFTER_FAILURE_MS) });
      this.log(`backup failed (${code}): ${message}`);
      // a missing drive is normal for a while; a real failure is shown to the user
      if (settings === this.settingsChanged && !['busy', 'index_busy', 'engine-not-ready', 'folder-missing', 'copy-not-tested'].includes(code)) this.notify(t('StarkLLM backup failed'), message);
      return { ok: false, code, message };
    } finally {
      this.running = false;
    }
  }

  async checkFolder(folder) {
    if (!folder) throw new BackupError('no-folder', MESSAGES['no-folder']);
    try {
      if (!(await this.fs.promises.stat(folder)).isDirectory()) throw new Error('not a folder');
    } catch {
      throw new BackupError('folder-missing', MESSAGES['folder-missing']);
    }
    const probe = path.join(folder, `.starkllm-write-test-${process.pid}-${this.now()}`);
    try {
      await this.fs.promises.writeFile(probe, 'x');
      await this.fs.promises.unlink(probe);
    } catch (e) {
      throw new BackupError(e.code === 'ENOSPC' ? 'disk-full' : 'folder-not-writable', MESSAGES[e.code === 'ENOSPC' ? 'disk-full' : 'folder-not-writable']);
    }
  }

  async engine(path_, options = {}) {
    const api = await this.getApi();
    if (!api || !api.token) throw new BackupError('engine-not-ready', MESSAGES['engine-not-ready']);
    let res;
    try {
      res = await this.fetchImpl(api.url + path_, { ...options, headers: { Authorization: `Bearer ${api.token}`, ...options.headers } });
    } catch {
      throw new BackupError('engine-not-ready', MESSAGES['engine-not-ready']);
    }
    if (!res.ok) {
      let detail = null;
      try {
        detail = (await res.json()).detail;
      } catch {
        // no body
      }
      const code = detail && detail.code;
      const error = new BackupError(MESSAGES[code] ? code : 'failed', (code && MESSAGES[code]) || (detail && detail.message) || `${MESSAGES.failed} (${res.status})`, code || null);
      error.status = res.status;
      throw error;
    }
    return res;
  }

  async backup(cfg) {
    await this.checkFolder(cfg.folder);
    const passphrase = await this.passphrase();
    if (passphrase == null) throw new BackupError('no-passphrase', MESSAGES['no-passphrase']);
    const base = '/api/v1/system/backup';
    const made = await (await this.engine(`${base}/create`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ passphrase })
    })).json();

    const name = this.freeName(cfg.folder, new Date(this.now()), made.report && made.report.index_left_out ? NO_INDEX : '');
    const final = path.join(cfg.folder, name);
    const part = final + '.part';
    try {
      const res = await this.engine(`${base}/download/${made.id}`);
      await pipeline(Readable.fromWeb(res.body), this.fs.createWriteStream(part));
      await this.fs.promises.rename(part, final);
    } catch (e) {
      await this.fs.promises.rm(part, { force: true }).catch(() => {});
      if (e.code === 'ENOSPC') throw new BackupError('disk-full', MESSAGES['disk-full']);
      throw e;
    }

    // a second restore test, of the copy that now lies in the user's folder
    let report;
    try {
      report = await this.verify(final, name, passphrase);
    } catch (e) {
      if (BAD_COPY.includes(e.engineCode)) {
        await this.fs.promises.rm(final, { force: true }).catch(() => {});
        throw new BackupError('copy-failed', MESSAGES['copy-failed']);
      }
      this.record({ untested: { folder: cfg.folder, file: name } });
      throw new BackupError('copy-not-tested', MESSAGES['copy-not-tested']);
    }
    await this.prune(cfg.folder, this.keepIn(cfg), name);
    return { file: name, report };
  }

  // A backup the user made by hand, saved where the Windows dialog said. The page cannot write it: the app allows its page
  // no files, and the attempt left an empty file (until 2.8.4). The file gets its name only when all of it was written,
  // so an older backup under this name stays when saving fails, and the engine keeps its copy for another try.
  async saveByHand(id, file, token) {
    if (!/^[0-9a-f]{32}$/.test(String(id))) throw new BackupError('failed', MESSAGES.failed);
    const headers = token ? { Authorization: `Bearer ${token}` } : {};   // the account that made it
    const part = `${file}.${crypto.randomBytes(4).toString('hex')}.part`;   // never a file of the user
    try {
      const res = await this.engine(`/api/v1/system/backup/download/${id}?keep=true`, { headers });
      await pipeline(Readable.fromWeb(res.body), this.fs.createWriteStream(part, { flags: 'wx' }));
      const { size } = await this.fs.promises.stat(part);
      const expected = Number(res.headers.get('content-length'));
      if (!size || (expected && size !== expected) || !(await this.hasMagic(part))) throw new BackupError('failed', MESSAGES.failed);
      await this.fs.promises.rename(part, file);
      await this.engine(`/api/v1/system/backup/download/${id}`, { method: 'DELETE', headers }).catch(() => {});
      return { ok: true, name: path.basename(file), size };
    } catch (e) {
      await this.fs.promises.rm(part, { force: true }).catch(() => {});
      if (e.status === 404) e.code = 'gone';                  // the page says that a new one is needed
      if (e instanceof BackupError) throw e;
      const code = e.code === 'ENOSPC' ? 'disk-full' : CANNOT_WRITE.includes(e.code) ? 'folder-not-writable' : 'failed';
      throw new BackupError(code, MESSAGES[code]);
    }
  }

  // The number of copies to keep, as it is set now (the user may have raised it during the run).
  keepIn(cfg) {
    const now = this.load();
    return now.folder === cfg.folder ? Math.max(now.keep, cfg.keep) : cfg.keep;
  }

  async verify(file, name, passphrase) {
    const form = new FormData();
    form.append('file', await this.fs.openAsBlob(file), name);
    form.append('passphrase', passphrase);
    const report = await (await this.engine('/api/v1/system/backup/verify', { method: 'POST', body: form })).json();
    return { documents: report.documents, rows: report.rows, protected: !!report.protected, size: report.size, ...(report.index_left_out ? { index_left_out: true } : {}) };
  }

  // A copy that was kept untested (see backup()). Returns its result when it is good now, null when there is none or it
  // is bad. Throws when it still cannot be tested. It is removed only when the engine finds it damaged; with a
  // passphrase that was changed since then it cannot be tested any more and is left alone.
  async testEarlierCopy(cfg) {
    const { folder, file } = cfg.untested || {};
    if (!file) return null;
    const passphrase = await this.passphrase();
    const full = path.join(folder, file);
    if (folder !== cfg.folder || passphrase == null || !BACKUP_NAME.test(file) || !this.fs.existsSync(full)) {
      if (folder !== cfg.folder || this.fs.existsSync(folder)) this.record({ untested: null });
      return null;
    }
    try {
      const report = await this.verify(full, file, passphrase);
      this.record({ untested: null });
      await this.prune(folder, this.keepIn(cfg), file);
      return { file, report };
    } catch (e) {
      if (!BAD_COPY.includes(e.engineCode)) throw new BackupError('copy-not-tested', MESSAGES['copy-not-tested']);
      if (e.engineCode !== 'wrong_passphrase') await this.fs.promises.rm(full, { force: true }).catch(() => {});
      this.record({ untested: null });
      this.log(`backup: the copy ${file} was not good (${e.engineCode})`);
      return null;
    }
  }

  freeName(folder, date, mark = '') {
    const base = `starkllm-${stamp(date)}`;
    let name = `${base}${mark}.starkbackup`;
    for (let n = 2; this.fs.existsSync(path.join(folder, name)); n++) name = `${base}-${n}${mark}.starkbackup`;
    return name;
  }

  // Certainly a whole backup with the search index: no mark in the name, not waiting for its test, and it can be read. A
  // copy from before the mark existed has none and is complete.
  async isComplete(folder, name) {
    const { untested } = this.load();
    if (name.includes(NO_INDEX) || (untested && untested.folder === folder && untested.file === name)) return false;
    return this.hasMagic(path.join(folder, name));
  }

  async hasMagic(full) {
    let file;
    try {
      file = await this.fs.promises.open(full, 'r');
      const { buffer, bytesRead } = await file.read(Buffer.alloc(MAGIC.length), 0, MAGIC.length, 0);
      return buffer.toString('latin1', 0, bytesRead) === MAGIC;
    } catch {
      return false;
    } finally {
      if (file) await file.close().catch(() => {});
    }
  }

  // Keeps the newest `keep` copies that this program made; touches nothing else. When none of them is complete, the newest
  // complete one stays too, and every newer one of which that is not known.
  async prune(folder, keep, justMade) {
    const names = (await this.fs.promises.readdir(folder)).filter((n) => BACKUP_NAME.test(n)).sort().reverse();
    const older = names.filter((n) => n !== justMade);
    let doomed = older.splice(Math.max(0, keep - 1));
    let complete = !justMade.includes(NO_INDEX);                  // it was tested just now
    for (const n of older) complete = complete || await this.isComplete(folder, n);
    const spared = [];
    for (const n of doomed) {
      if (complete) break;
      if (n.includes(NO_INDEX)) continue;
      spared.push(n);
      complete = await this.isComplete(folder, n);
    }
    doomed = doomed.filter((n) => !spared.includes(n));
    for (const n of doomed) await this.fs.promises.rm(path.join(folder, n), { force: true });
    return doomed;
  }
}

module.exports = { BackupScheduler, BackupError, BACKUP_NAME, MESSAGES, DEFAULTS };
