// M3 (docs/macos-test-plan.md): the user's data on a Mac. Names of files, a deleted workspace, quitting and being killed at
// bad moments, a second start, a port in use, an engine left over, encryption at rest with the Keychain (and a wrong or
// missing key), backup and restore, the app in another place, a small case-sensitive disk that fills up.
//   node mac-safety.mjs <StarkLLM.app> <folder with letters> [out folder]
import crypto from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { scenario, session, must, fail, say, sh, sleep, until, read, engineProcesses, userData, setUserData, api } from './mac-app.mjs';

const [appPath, letters, out = 'out-safety'] = process.argv.slice(2);
const kb = path.join(os.homedir(), 'Documents', 'StarkLLM Knowledge Base');
const db = () => path.join(userData(), 'data', 'starkllm.db');
const integrity = () => sh('/usr/bin/sqlite3', db(), 'PRAGMA integrity_check;');
// Persian letters as code points (docs/RULES.md, R2): a name written from right to left
const PERSIAN = String.fromCodePoint(0x646, 0x627, 0x645, 0x647, 0x20, 0x6f1);
const NFC = 'Größe Übung'.normalize('NFC');
const NFD = NFC.normalize('NFD');
const sha = (f) => crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');
// files under a folder that hold one of these texts, also in UTF-16
function holders(dir, texts) {
  const found = [];
  const walk = (d) => {
    for (const e of fs.readdirSync(d, { withFileTypes: true })) {
      const p = path.join(d, e.name);
      if (e.isDirectory()) walk(p);
      else if (e.isFile()) {
        let b;
        // gone since it was listed (a journal of the running database): it holds nothing any more
        try { b = fs.readFileSync(p); } catch (x) { if (x.code === 'ENOENT') continue; throw x; }
        for (const t of texts) if (b.includes(t) || b.includes(Buffer.from(t, 'utf16le'))) found.push(`${path.relative(dir, p)} (${t})`);
      }
    }
  };
  walk(dir);
  return found;
}

await scenario(out, async (start) => {
  let app = start(appPath);
  await app.ready();
  let s = await session();

  // 1. names of files and folders
  const ws = await s.workspace(`Über ${PERSIAN}`);
  const text = (n) => Buffer.from(`Brief Nummer ${n} der Stadtwerke, Betrag ${n}0,00 EUR.\n`);
  const names = [`${NFC}.txt`, `mit  Leer zeichen.txt`, `${PERSIAN}.txt`, `it's "100 %" & #1.txt`, `${'lang'.repeat(40)}.txt`];
  const ids = {};
  for (const [i, n] of names.entries()) {
    const d = await s.upload(ws, text(i + 1), n, 'text/plain');
    await s.indexed(ws, d.id);
    ids[n] = d.id;
    must((await s.text(ws, d.id)).includes(`Brief Nummer ${i + 1} `), `the text of ${n} is not read`);
  }
  const listed = await s.call('GET', `/api/v1/documents/${ws}`);
  for (const n of [`${NFC}.txt`, `${PERSIAN}.txt`]) must(listed.some((d) => d.filename.normalize('NFC') === n.normalize('NFC')), `${n} is not listed: ${listed.map((d) => d.filename)}`);
  // the knowledge base folder: names as macOS may store them (decomposed), seen once and not again as new
  const dir = path.join(kb, NFD);
  fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(path.join(dir, `${NFD}.txt`), text(8));
  fs.writeFileSync(path.join(dir, `${PERSIAN}.txt`), text(9));
  const folder = await s.call('POST', '/api/v1/knowledge-base/folders', { json: { folder_path: path.join(kb, NFC), folder_name: 'Namen' } });
  const first = await s.call('POST', `/api/v1/knowledge-base/folders/${folder.id}/sync`, { json: {} });
  const second = await s.call('POST', `/api/v1/knowledge-base/folders/${folder.id}/sync`, { json: {} });
  must(first.added === 2 && first.indexed === 2 && first.failed === 0, `knowledge base: ${JSON.stringify(first)}`);
  must(second.added === 0 && second.deleted === 0, `the same files are new again: ${JSON.stringify(second)}`);
  // asked for by its other spelling (composed, upper case) it is the same folder on this disk
  const same = await s.call('POST', '/api/v1/knowledge-base/folders', { expect: true, json: { folder_path: path.join(kb, NFC.toUpperCase()), folder_name: 'Namen 2' } });
  say(`names: ${names.length} uploads, knowledge base in NFD: ${JSON.stringify(first)}, again: ${JSON.stringify(second)}; the folder in upper case: HTTP ${same.status} ${same.body.slice(0, 120)}`);

  // 2. a deleted workspace is gone, also on the disk
  const gone = await s.workspace('Wird gelöscht');
  const d1 = await s.upload(gone, Buffer.from('Geheimwort Zitronenfalter 77, Brief.\n'), 'weg.txt', 'text/plain');
  await s.indexed(gone, d1.id);
  must(holders(path.join(userData(), 'data'), ['Zitronenfalter']).length > 0, 'the test word is not on the disk before the deletion');
  await s.call('DELETE', `/api/v1/workspaces/${gone}`);
  must((await s.call('GET', `/api/v1/documents/${gone}`, { expect: true })).status === 404, 'the deleted workspace still answers');
  must(!fs.existsSync(path.join(userData(), 'data', 'uploads', String(gone), 'weg.txt')), 'its file is still there');
  say(`deleted workspace: answers 404; places on the disk that still hold its word: ${holders(path.join(userData(), 'data'), ['Zitronenfalter']).join(', ') || 'none'}`);

  // 3. quit in the middle of an answer, and of an indexing
  // the wait for a long document indexed after a restart: the speed of the macOS runners varies by a factor of two or more
  const INDEX_WAIT_S = 1500;
  const rechnung = await s.upload(ws, path.join(letters, 'rechnung.png'), 'rechnung.png', 'image/png');
  await s.indexed(ws, rechnung.id);
  const asking = s.ask(ws, 'Schreibe einen langen Text über die Rechnung.').catch((e) => e);
  await sleep(4000);
  // 500 paragraphs: embedding them takes minutes on the CI runner (3 threads, no GPU), far longer than the 1.5 s before
  // the quit (checked below) and the 2 s before the kill -9 of step 5; 1500 took 400-850 s and once more than 900 s
  const big = Buffer.from(Array.from({ length: 500 }, (_, i) => `Absatz ${i}: Die Stadtwerke liefern Strom, Posten ${i * 7}, zahlbar bis zum 3. Januar 2027.`).join('\n\n'));
  const long = await s.upload(ws, big, 'lang.txt', 'text/plain');
  await sleep(1500);
  const during = await s.call('GET', `/api/v1/documents/${ws}/documents/${long.id}/status`);
  must(!/indexed/i.test(during.status), 'the document was indexed before the app was quit: nothing was interrupted');
  const tQuit = await app.quit();
  await asking;
  must(integrity() === 'ok', `database after quitting: ${integrity()}`);
  say(`quit in an answer and an indexing: ended after ${tQuit.toFixed(1)} s, database ok`);
  app = start(appPath, { name: 'app-2' });
  await app.ready();
  s = await session();
  await s.indexed(ws, long.id, INDEX_WAIT_S);
  say(`started again: the interrupted document (${during.status}) was indexed`);

  // 4. a second start while it runs: it ends by itself, the first one stays
  const other = start(appPath, { name: 'app-second', args: ['--remote-debugging-port=0', '--inspect=127.0.0.1:0'] });
  await until('the second start ends', 30, () => other.exited);
  must(!app.exited && engineProcesses().length === 1, 'the second start disturbed the first');
  say(`second start: ${other.exited}; one app, one engine`);

  // 5. the engine killed: the app stays, and starts it again after 2 s (engine-watch-core.js). The app killed at exactly that
  // moment and opened again: the engine that is still starting has the port, and there is never a second one on the data
  const again = await s.upload(ws, big, 'lang2.txt', 'text/plain');
  await sleep(2000);
  const killed = engineProcesses()[0].pid;
  process.kill(killed, 'SIGKILL');
  await until('the killed engine is gone', 10, () => !engineProcesses().some((p) => p.pid === killed), 100);
  must(integrity() === 'ok', `database after kill -9 of the engine in an indexing: ${integrity()}`);
  const next = await until('the app starts the engine again', 60, () => { app.alive(); return engineProcesses()[0]; }, 100);
  app.child.kill('SIGKILL');
  await until('the killed app is gone', 20, () => app.exited);
  app = start(appPath, { name: 'app-3' });
  await app.ready();
  s = await session();
  const running = engineProcesses();
  must(running.length === 1 && running[0].pid === next.pid, `one engine, the one that was starting (${next.pid}): ${JSON.stringify(running)}`);
  await s.indexed(ws, again.id, INDEX_WAIT_S);
  say('engine killed in an indexing: the app lives on, database ok; app killed while the engine started again: the next app took that engine, no second one, indexed');
  app.child.kill('SIGKILL');
  await until('the killed app is gone', 20, () => app.exited);
  await sleep(1500);
  const left = engineProcesses();
  must(left.length === 1 && left[0].ppid === 1, `after kill -9 of the app: ${JSON.stringify(left)}`);
  // another model choice makes another engine build: the old engine must not be a dead end
  const models = path.join(userData(), 'models.json');
  const saved = read(models);
  fs.writeFileSync(models, JSON.stringify({ ...JSON.parse(saved), vision: 'nomic-embed-text' }));
  app = start(appPath, { name: 'app-4' });
  await app.ready();
  const now = engineProcesses();
  must(now.length === 1 && now[0].pid !== left[0].pid && now[0].ppid !== 1, `the engine left over was not replaced: ${JSON.stringify(now)}`);
  await app.quit();
  must(!engineProcesses().length, 'an engine is left after quitting');
  fs.writeFileSync(models, saved);
  say('app killed: its engine stayed alone, the next start replaced it, quitting ended it');

  // 6. the port is in use by another program: a page that says so, nothing changed; then free again and Retry
  const before = sha(db());
  const squatter = http.createServer((_q, r) => r.end('something else')).listen(5173, '127.0.0.1');
  app = start(appPath, { name: 'app-port' });
  const shown = await until('the page about the port', 300, async () => { app.alive(); const t = await app.tryPage("document.querySelector('a[href^=\"starkllm-retry:\"]') ? document.body.innerText : ''"); return t; });
  must(integrity() === 'ok', 'the database is damaged');
  await app.screenshot('port-in-use.png');
  say(`port in use: ${shown.replace(/\s+/g, ' ').slice(0, 260)}; database file ${sha(db()) === before ? 'unchanged' : 'changed (not damaged)'}`);
  await new Promise((r) => squatter.close(r));
  app.logFrom = read(path.join(userData(), 'engine.log')).length;
  await app.page("document.querySelector('a[href^=\"starkllm-retry:\"]').click(), true").catch(() => {});
  await app.ready();
  s = await session();
  say('port free, Retry pressed: running');

  // 7. protection at rest with the Keychain
  const secretWord = 'Rhabarberkompott 4242';
  const vault = await s.workspace('Geschützt');
  const note = await s.upload(vault, Buffer.from(`${secretWord}: Vertrag mit dem Vermieter.\n`), 'vertrag.txt', 'text/plain');
  await s.indexed(vault, note.id);
  must(holders(path.join(userData(), 'data'), [secretWord]).length > 0, 'the test word is not on the disk before the protection');
  const made = await app.page('starkllmDesktop.protection.createKey()', { seconds: 90 });
  must(made && made.recoveryKey, `no key: ${JSON.stringify(made)}`);
  const idle = () => until('the migration', 600, async () => { const st = await s.call('GET', '/api/v1/system/protection/status'); return !st.running && st; });
  await s.call('POST', '/api/v1/system/protection/migrate', { json: { direction: 'enable' } });
  await sleep(1500);
  must((await idle()).enabled, 'protection did not switch on');
  await s.call('POST', '/api/v1/system/protection/vectors/migrate', { json: { mode: 'secure' } });
  await sleep(1500);
  must((await idle()).vector_mode === 'secure', 'the search index is not encrypted');
  await s.call('POST', '/api/v1/system/protection/finalize', { json: {} });
  await app.quit();
  const plain = holders(path.join(userData(), 'data'), [secretWord]);
  say(`protection on: files in data/ that still hold the word: ${plain.join(', ') || 'none'}`);
  must(!plain.length, `the text is readable on the disk: ${plain}`);
  app = start(appPath, { name: 'app-vault' });
  await app.ready();
  s = await session();
  must((await s.text(vault, note.id)).includes(secretWord), 'after a restart the document cannot be read with the key of the Keychain');
  say('restart: unlocked with the key from the Keychain, the document is readable');
  await app.quit();

  // 8. a key that cannot be opened, and a missing key: refused, nothing overwritten; the recovery key opens it
  const dirP = path.join(userData(), 'protection');
  const wrapped = path.join(dirP, 'data-key.wrapped');
  const good = fs.readFileSync(wrapped);
  const recovery = sha(path.join(dirP, 'data-key.recovery.json'));
  const locked = async (what, name) => {
    app = start(appPath, { name });
    await app.ready();
    s = await session();
    const st = await s.call('GET', '/api/v1/system/protection/status');
    must(st.enabled && !st.key_available, `${what}: the engine has a key: ${JSON.stringify(st)}`);
    const r = await s.call('GET', `/api/v1/documents/${vault}/documents/${note.id}/content`, { expect: true });
    must(!r.body.includes(secretWord), `${what}: the document is readable`);
    const up = await s.call('POST', `/api/v1/documents/${vault}/ingest-note`, { expect: true, json: { title: 'Neu', content: 'Text' } });
    const create = await app.page('starkllmDesktop.protection.createKey()', { seconds: 60 });
    must(sha(path.join(dirP, 'data-key.recovery.json')) === recovery, `${what}: the recovery envelope was overwritten (${JSON.stringify(create)})`);
    must(!create.recoveryKey, `${what}: a new key was made over the old data`);
    say(`${what}: locked; reading HTTP ${r.status}, adding a note HTTP ${up.status}, making a new key: ${create.error}`);
  };
  fs.writeFileSync(wrapped, Buffer.concat([good.subarray(0, good.length - 8), Buffer.alloc(8, 1)]));
  const bad = sha(wrapped);
  await locked('damaged key', 'app-badkey');
  must(sha(wrapped) === bad, 'the damaged key file was changed');
  await app.quit();
  fs.renameSync(wrapped, `${wrapped}.away`);
  await locked('missing key', 'app-nokey');
  must(!fs.existsSync(wrapped), 'a key file was made');
  const rec = await app.page(`starkllmDesktop.protection.recover(${JSON.stringify(made.recoveryKey)})`, { seconds: 60 });
  must(rec && rec.ok, `recovery: ${JSON.stringify(rec)}`);
  must((await s.text(vault, note.id)).includes(secretWord), 'the recovery key does not open the data');
  say('the recovery key opens the data again');

  // 9. backup and restore
  const pass = 'mac scenario backup passphrase';
  const b = await s.call('POST', '/api/v1/system/backup/create', { json: { passphrase: pass } });
  const file = (await s.call('GET', `/api/v1/system/backup/download/${b.id}`, { raw: true })).data;
  must(!file.includes(secretWord), 'the backup is readable');
  const send = (url, p) => { const f = new FormData(); f.append('file', new Blob([file]), 'x.backup'); f.append('passphrase', p); return s.call('POST', url, { form: f, expect: true }); };
  const wrong = await send('/api/v1/system/backup/verify', 'not the passphrase');
  must(wrong.status === 403, `wrong passphrase: HTTP ${wrong.status}`);
  const ok = await send('/api/v1/system/backup/verify', pass);
  must(ok.status === 200, `verify: HTTP ${ok.status} ${ok.body.slice(0, 200)}`);
  await s.call('DELETE', `/api/v1/workspaces/${vault}`);
  const restored = await send('/api/v1/system/backup/restore', pass);
  must(restored.status === 200, `restore: HTTP ${restored.status} ${restored.body.slice(0, 300)}`);
  s = await session();
  must((await s.call('GET', '/api/v1/workspaces/')).some((w) => w.id === vault), 'the deleted workspace is not back');
  must((await s.text(vault, note.id)).includes(secretWord), 'its document cannot be read');
  await app.quit();
  must(integrity() === 'ok', 'database after the restore');
  say(`backup ${(file.length / 1e6).toFixed(1)} MB: wrong passphrase refused, verified, restored; workspace and document are back`);

  // 10. the app in another place (as after replacing it): the data stays
  const moved = path.join(path.dirname(appPath), 'Neuer Ordner Ü', 'StarkLLM.app');
  fs.mkdirSync(path.dirname(moved), { recursive: true });
  sh('/usr/bin/ditto', appPath, moved);
  app = start(moved, { name: 'app-moved' });
  await app.ready();
  s = await session();
  must((await s.text(vault, note.id)).includes(secretWord), 'the data is not there for the moved app');
  await app.quit();
  say('the app copied to another folder (with a space and an umlaut in its path): same data, same key');

  // 11. a small case-sensitive disk that fills up (user data there)
  const img = path.join(os.tmpdir(), 'small.dmg');
  sh('/usr/bin/hdiutil', 'create', '-size', '140m', '-fs', 'Case-sensitive APFS', '-volname', 'SmallDisk', '-ov', img);
  sh('/usr/bin/hdiutil', 'attach', img, '-nobrowse');
  const small = '/Volumes/SmallDisk/user';
  must(fs.existsSync('/Volumes/SmallDisk'), 'the small disk is not there');
  fs.mkdirSync(small);
  const home = userData();
  fs.copyFileSync(path.join(home, 'models.json'), path.join(small, 'models.json'));
  setUserData(small);
  app = start(appPath, { name: 'app-small', args: [`--user-data-dir=${small}`] });
  await app.ready();
  s = await session();
  const w2 = await s.workspace('klein');
  const one = await s.upload(w2, text(1), 'a.txt', 'text/plain');
  const two = await s.upload(w2, text(2), 'A.txt', 'text/plain');
  await s.indexed(w2, one.id);
  await s.indexed(w2, two.id);
  must((await s.text(w2, one.id)).includes('Nummer 1 ') && (await s.text(w2, two.id)).includes('Nummer 2 '), 'a.txt and A.txt are mixed up on a case-sensitive disk');
  const st = fs.statfsSync('/Volumes/SmallDisk');
  // in pieces, until it is full: APFS takes less than it says is free
  const filler = fs.openSync('/Volumes/SmallDisk/filler', 'w');
  let filled = 0;
  const freeNow = () => Number(fs.statfsSync('/Volumes/SmallDisk').bavail) * Number(st.bsize);
  // APFS may report more free space once a fill is on the disk (seen: 8.8 MB free after filling, run 48120655126):
  // fill again while more than 4 MB are free, at most four rounds
  for (let round = 0, full = false; round < 4 && !full && freeNow() > 4e6; round++) {
    const goal = freeNow() - 3e6;
    let wrote = 0;
    try { while (wrote < goal) wrote += fs.writeSync(filler, Buffer.alloc(2e5)); } catch (e) { must(e.code === 'ENOSPC', `filling the small disk: ${e.message}`); full = true; }
    filled += wrote;
    try { fs.fsyncSync(filler); } catch (e) { /* full: what is written stays */ }
  }
  fs.closeSync(filler);
  must(filled > 5e6, `the small disk took only ${filled} bytes`);
  // text that cannot be packed smaller (random bytes as base64), larger than what is left: it must not fit, however
  // it is written; a word repeated 12 MB times may fit where 12 MB do not
  // APFS keeps reporting a few MB free that cannot be filled (seen 8.1 and 8.8 MB): size the text from what is left,
  // at least 2.25 times that in random bytes and at least 12 MB of text, so it cannot fit however much of it is real
  const free = Number(fs.statfsSync('/Volumes/SmallDisk').bavail) * Number(st.bsize);
  must(free < 20e6, `the small disk still has ${(free / 1e6).toFixed(1)} MB free after filling`);
  const noise = crypto.randomBytes(Math.ceil(Math.max(9e6, free * 2.25))).toString('base64');
  const full = await s.call('POST', `/api/v1/documents/${w2}/upload`, { expect: true, form: (() => { const f = new FormData(); f.append('file', new Blob([noise]), 'gross.txt'); return f; })() });
  await sleep(3000);
  app.alive();
  must((await fetch(`${api}/health`)).ok, 'the engine does not answer on a full disk');
  say(`disk full: upload HTTP ${full.status} ${full.body.slice(0, 160)}`);
  must(full.status >= 400, 'a file that does not fit was taken');
  fs.rmSync('/Volumes/SmallDisk/filler');
  must(integrity() === 'ok', `database after the full disk: ${integrity()}`);
  must((await s.text(w2, one.id)).includes('Nummer 1 '), 'the earlier document is gone');
  const three = await s.upload(w2, text(3), 'danach.txt', 'text/plain');
  await s.indexed(w2, three.id);
  await app.quit();
  setUserData(home);
  sh('/usr/bin/hdiutil', 'detach', '/Volumes/SmallDisk', '-force');
  say('space again: the database is ok, earlier documents are there, new ones are taken; a.txt and A.txt kept apart');
});
