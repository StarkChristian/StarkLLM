// M4 (docs/macos-test-plan.md): privacy, looked at from outside the app: packets by process (tcpdump on pktap), open
// sockets (lsof), files written (fs_usage and the disk itself). Fully offline: a whole start, a letter, a question and
// several attempts to connect; a positive control shows that the capture sees the app when it may connect.
//   node mac-privacy.mjs <StarkLLM.app> <folder with letters> [out folder]      needs sudo, only for a test machine
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { scenario, session, must, say, sh, sleep, until, read, userData, engineProcesses } from './mac-app.mjs';

const [appPath, letters, out = 'out-privacy'] = process.argv.slice(2);
const NAMES = /\b(StarkLLM|StarkLLM Helper[^.]*|python3(\.\d+)?|tesseract|ollama)\b/;
const SECRET = 'Pflaumenmus 8787';
const HOME = os.homedir();
const isLocal = (a) => /^(127\.|::1|localhost|\*|0\.0\.0\.0|fe80:|ff0|224\.|239\.|255\.)/.test(a.replace(/^\[/, ''));

// packets of our programs, with the process name on each line
function capture(file) {
  const fd = fs.openSync(file, 'w');
  const p = spawn('/usr/bin/sudo', ['/usr/sbin/tcpdump', '-i', 'pktap,all', '-k', 'NP', '-n', '-l', '-q', 'not (host 127.0.0.1 or host ::1)'], { stdio: ['ignore', fd, fd] });
  return {
    stop: async () => { await sleep(1500); sh('/usr/bin/sudo', '/usr/bin/pkill', '-INT', 'tcpdump'); await sleep(1500); p.kill(); },
    lines: () => read(file).split('\n').filter((l) => /\(proc |\bproc\b|\(.*pid/.test(l) || NAMES.test(l)).filter((l) => NAMES.test(l.slice(0, 160))),
    all: () => read(file).split('\n').length,
  };
}

// the open internet sockets of the app, its children, the engine and Ollama
function sockets() {
  const rows = sh('/bin/ps', '-axww', '-o', 'pid=,command=').split('\n').filter((l) => l.includes(appPath) || /serve_native\.py|\/ollama( |$)|ollama-test/.test(l)).map((l) => l.trim().split(/\s+/)[0]);
  if (!rows.length) return [];
  return sh('/usr/sbin/lsof', '-nP', '-a', '-i', '-p', rows.join(',')).split('\n').slice(1);
}
const remote = () => sockets().filter((l) => { const m = l.match(/->(\[?[^\]\s]+\]?):\d+/); return m && !isLocal(m[1]); });
const listeners = () => sockets().filter((l) => /\(LISTEN\)|UDP \S+:\d+$/.test(l)).map((l) => l.replace(/^(\S+)\s+(\d+).*?(TCP|UDP) /, '$1 $3 '));
const outside = () => listeners().filter((l) => { const a = (l.match(/(TCP|UDP) (\S+):\d+/) || [])[2] || ''; return a && !/^(127\.0\.0\.1|\[::1\]|localhost)$/.test(a); });

await scenario(out, async (start) => {
  const marker = path.join(out, 'marker');
  fs.writeFileSync(marker, '');
  const bundleBefore = new Set(sh('/usr/bin/find', appPath).split('\n').filter(Boolean));
  // files the programs open for writing, by name of the program
  const usage = fs.openSync(path.join(out, 'fs_usage.txt'), 'w');
  const fsu = spawn('/usr/bin/sudo', ['/usr/bin/fs_usage', '-w', '-f', 'filesys', 'StarkLLM', 'python3.11', 'tesseract'], { stdio: ['ignore', usage, usage] });

  // 1. switch to fully offline, then a whole start in that state
  let app = start(appPath);
  await app.ready();
  const st = await app.page('starkllmDesktop.setOffline(true)', { seconds: 60 });
  must(st.offline && st.engine && st.engine !== 'error', `offline: ${JSON.stringify(st)}`);
  await app.quit();
  await sleep(2000);
  sh('/usr/bin/pkill', '-f', 'ollama'); // the next start starts it again, inside the capture
  await sleep(2000);
  const cap = capture(path.join(out, 'offline.txt'));
  await sleep(3000);
  const seen = new Set();
  const watch = setInterval(() => { for (const l of remote()) seen.add(l); }, 400);
  app = start(appPath, { name: 'app-offline' });
  await app.ready();
  let s = await session();
  const ws = await s.workspace('Privat');
  const letter = await s.upload(ws, path.join(letters, 'rechnung.png'), 'rechnung.png', 'image/png');
  await s.indexed(ws, letter.id);
  const note = await s.upload(ws, Buffer.from(`${SECRET}: Befund vom Arzt, Termin am 14.12.2026.\n`), 'befund.txt', 'text/plain');
  await s.indexed(ws, note.id);
  const a = await s.ask(ws, 'Wie hoch ist der Rechnungsbetrag?');
  must(a.text.includes('128,40'), `offline answer: ${a.text}`);
  // attempts to connect: each must be refused
  const tries = {
    'web search': await s.ask(ws, 'Was schreibt das Internet heute über Strompreise?', { use_web_search: true }).then((r) => `answered without it: ${r.text.slice(0, 60).replace(/\s+/g, ' ')}`, (e) => e.message.slice(0, 120)),
    'OCR language': await s.call('POST', '/api/v1/ocr/languages/spa/install', { expect: true }).then((r) => `HTTP ${r.status}`),
    'model download': await s.call('POST', '/api/v1/chat/models/pull', { expect: true, json: { model_name: 'all-minilm' }, seconds: 60 }).then((r) => `HTTP ${r.status} ${r.body.slice(0, 120).replace(/\s+/g, ' ')}`),
    'web page': await s.call('POST', `/api/v1/documents/${ws}/ingest-url`, { expect: true, json: { url: 'https://example.com/' } }).then((r) => `HTTP ${r.status}`),
    'prices widget': await s.call('GET', '/api/v1/dashboard/market-prices', { expect: true }).then((r) => `HTTP ${r.status}`),
    'update check': JSON.stringify(await app.page('starkllmDesktop.checkForUpdates()')),
    'page fetch': await app.page("fetch('https://example.com/').then((r) => 'answered ' + r.status, (e) => 'refused: ' + e.message)"),
  };
  await sleep(4000);
  clearInterval(watch);
  await cap.stop();
  for (const [k, v] of Object.entries(tries)) console.log(`  ${k}: ${v}`);
  must(!/^HTTP 2/.test(tries['OCR language']) && !/^HTTP 2/.test(tries['web page']) && /^refused/.test(tries['page fetch']), 'an attempt to connect was not refused');
  const packets = cap.lines();
  fs.writeFileSync(path.join(out, 'offline-ours.txt'), packets.join('\n'));
  say(`fully offline: ${cap.all()} packets of the machine captured, ${packets.length} of our programs, ${seen.size} sockets to other machines`);
  must(cap.all() > 20, 'the capture saw nothing at all');
  // who and where, not only that: one line per program and address. It fails at the end, so that the rest is seen too
  const who = {};
  for (const l of packets) {
    const m = l.match(/proc ([^:,)]+):(\d+).*? IP6? (\S+) > (\S+):/);
    const k = m ? `${m[1]} (${m[2]}) ${[m[3], m[4]].find((a) => !/^(192\.168\.|10\.|172\.(1[6-9]|2\d|3[01])\.|fe80|fd)/.test(a)) || m[4]}` : l.slice(0, 100);
    who[k] = (who[k] || 0) + 1;
  }
  const engines = engineProcesses().map((e) => e.pid).join();
  for (const [k, n] of Object.entries(who)) console.log(`  connection while fully offline: ${k}, ${n} packets (engine is process ${engines})`);
  // open items: this scenario is red for them until they are closed, and they are named so that anything else stands out
  const OPEN_ITEMS = { 'open item 1': /^ollama \(/, 'open item 2': new RegExp(`^python3(\\.\\d+)? \\((${engines.replace(/,/g, '|')})\\)`) };
  const addressOf = (k) => k.split(' ').pop().replace(/\.\d+$/, '');
  const itemOf = (k) => Object.keys(OPEN_ITEMS).find((i) => OPEN_ITEMS[i].test(k));
  const items = {};
  const rest = [];
  for (const k of Object.keys(who)) {
    // the kernel sends what is left of a program's connection: it belongs to the item with the same address
    const i = itemOf(k) || (/^kernel_task /.test(k) && Object.keys(who).filter((o) => addressOf(o) === addressOf(k)).map(itemOf).find(Boolean));
    if (i) (items[i] = items[i] || []).push(k); else rest.push(k);
  }
  const held = new Set(Object.values(items).flat().map(addressOf));
  const sockets2 = [...seen].filter((l) => !held.has((l.match(/->\[?([^\]\s]+?)\]?:\d+/) || [])[1]));
  for (const i of Object.keys(OPEN_ITEMS)) say(`expected red, ${i}: ${items[i] ? items[i].length + ' kind(s) of connection' : 'not seen in this run'}`);
  say(`red that is not expected: ${rest.concat(sockets2).join('; ') || 'none'}`);
  const broken = packets.length || seen.size ? `connections while fully offline; expected: ${Object.keys(items).join(', ') || 'none'}; not expected: ${rest.concat(sockets2).join('; ') || 'none'}` : '';
  const blocked = await app.page('starkllmDesktop.getNetworkLog(500)');
  say(`the app's own list while offline: ${blocked.length} entries, all blocked: ${blocked.every((e) => e.outcome === 'blocked')}`);

  // 2. positive control: online, the same capture sees a download the user asked for, and the app lists it
  const on = await app.page('starkllmDesktop.setOffline(false)', { seconds: 60 });
  must(!on.offline, 'could not go online again');
  const cap2 = capture(path.join(out, 'online.txt'));
  await sleep(3000);
  const ocr = await s.call('POST', '/api/v1/ocr/languages/spa/install', { expect: true });
  must(ocr.status === 200, `OCR language online: HTTP ${ocr.status} ${ocr.body.slice(0, 200)}`);
  await cap2.stop();
  const online = cap2.lines();
  const net = JSON.stringify(await s.call('GET', '/api/v1/privacy/network-log'));
  say(`online control: ${online.length} packets of our programs for one OCR language; the network list names ${[...new Set(net.match(/[a-z0-9.-]*github[a-z]*\.com/g) || [])].join(', ')}`);
  must(online.length > 0, 'the capture does not see our programs: the offline result means nothing');
  must(/github/.test(net), 'the download is not in the network list');

  // 3. who can reach it: nothing but this Mac, until the phone link is turned on
  await sleep(1000);
  must(!outside().length, `listening for other machines: ${outside()}`);
  const lan = Object.values(os.networkInterfaces()).flat().find((i) => i && i.family === 'IPv4' && !i.internal);
  const reach = (port) => fetch(`http://${lan.address}:${port}/health`, { signal: AbortSignal.timeout(3000) }).then(() => true, () => false);
  must(!(await reach(5173)) && !(await reach(11434)), 'the engine or Ollama answers on the address of the network');
  const before = listeners();
  await app.page('starkllmDesktop.phoneLink.setEnabled(true)', { seconds: 60 });
  const opened = await until('the phone link listens', 30, () => outside().length && outside());
  await app.page('starkllmDesktop.phoneLink.setEnabled(false)', { seconds: 60 });
  await until('the phone link is closed', 30, () => !outside().length);
  say(`listening: ${before.join('; ')}; phone link on: ${opened.join('; ')}; off again: nothing for other machines`);

  // 4. logs without contents, files only where they belong
  await app.quit();
  fsu.kill();
  sh('/usr/bin/sudo', '/usr/bin/pkill', '-INT', 'fs_usage');
  await sleep(1500);
  const words = [SECRET, 'Befund vom Arzt', '128,40', 'Musterstadt'];
  const logs = fs.readdirSync(userData()).filter((f) => /\.log$/.test(f)).map((f) => path.join(userData(), f))
    .concat([path.join(userData(), 'data', 'network_log.jsonl'), path.join(out, 'app.log'), path.join(out, 'app-offline.log')]).filter((f) => fs.existsSync(f));
  const leaks = logs.flatMap((f) => words.filter((w) => read(f).includes(w)).map((w) => `${path.basename(f)}: ${w}`));
  say(`logs looked at: ${logs.map((f) => path.basename(f)).join(', ')}; contents found: ${leaks.join(', ') || 'none'}`);
  must(!leaks.length, `a log holds letter contents: ${leaks}`);

  const ALLOWED = [userData(), `${HOME}/Library/Caches/StarkLLM`, `${HOME}/Library/Caches/com.starkllm.desktop`, `${HOME}/Library/Logs/StarkLLM`,
    `${HOME}/Library/Preferences/com.starkllm.desktop`, `${HOME}/Library/Saved Application State/com.starkllm.desktop`, `${HOME}/Library/HTTPStorages/com.starkllm.desktop`,
    `${HOME}/Library/Keychains`, `${HOME}/Documents/StarkLLM Knowledge Base`, '/private/var/folders', '/var/folders', '/dev/', os.tmpdir(), path.resolve(out)];
  // fs_usage cuts long paths at the front. Such a path (its first folder is not one of the disk's) is accepted only when a
  // file that is there under a known place ends with it and nothing in the app's bundle does: the bytecode folder repeats
  // the bundle's path, and a file written into the bundle must still be seen. Python renames name.pyc.<number> to name.pyc
  const under = (...dirs) => sh('/usr/bin/find', ...dirs.filter((d) => fs.existsSync(d))).split('\n').filter(Boolean);
  const known = under(`${HOME}/Library/Caches/StarkLLM`, userData());
  const inBundle = under(appPath);
  // and the bundle itself, without fs_usage: the same files as at the start, none of them changed since
  const changed = sh('/usr/bin/find', appPath, '-newer', marker).split('\n').filter(Boolean);
  const other = inBundle.filter((f) => !bundleBefore.has(f)).concat([...bundleBefore].filter((f) => !inBundle.includes(f)));
  say(`the app's bundle: ${inBundle.length} entries, ${other.length} added or removed, ${changed.length} changed since the start`);
  must(inBundle.length > 1000 && !other.length && !changed.length, `the bundle changed: ${other.concat(changed).slice(0, 5)}`);
  const cutButKnown = (p) => {
    // cut exactly behind the bytecode folder it looks like a file of the bundle: the same rule, for bytecode only
    const bytecode = p.startsWith(`${appPath}/`) && /\.pyc(\.\d+)?$/.test(p);
    if (!bytecode && fs.existsSync(`/${p.split('/')[1]}`)) return false;
    const end = p.replace(/\.pyc\.\d+$/, '.pyc');
    return known.some((f) => f.endsWith(end)) && !inBundle.some((f) => f.endsWith(end));
  };
  const written = new Set();
  for (const l of read(path.join(out, 'fs_usage.txt')).split('\n')) {
    const m = l.match(/\s(open|open_nocancel|openat|guarded_open_np|mkdir|rename|link|symlink)\s.*?(\(([RWCATEXVKFDMO_]+)\))?\s+(\/\S.*?)\s{2,}\d+\.\d+/);
    if (!m || (/open/.test(m[1]) && !/W|C|T/.test(m[3] || ''))) continue;
    if (/\[\s*\d+\]/.test(l.slice(0, l.indexOf(m[4])))) continue; // failed
    if (!ALLOWED.some((a) => m[4].startsWith(a)) && !cutButKnown(m[4])) written.add(m[4]);
  }
  say(`files opened for writing outside the known places: ${[...written].slice(0, 15).join(', ') || 'none'} (${read(path.join(out, 'fs_usage.txt')).split('\n').length} file accesses recorded)`);
  // the words themselves, anywhere in the user's folders and the temporary folders, in files changed since the start
  const newer = sh('/usr/bin/find', HOME, os.tmpdir(), '/private/tmp', '-type', 'f', '-newer', marker, '-size', '-80M', '-not', '-path', `${userData()}/*`, '-not', '-path', `${path.resolve(out)}/*`).split('\n').filter(Boolean);
  const spread = newer.filter((f) => { try { const b = fs.readFileSync(f); return [SECRET, 'Befund vom Arzt'].some((w) => b.includes(w) || b.includes(Buffer.from(w, 'utf16le'))); } catch (e) { return false; } });
  say(`files changed since the start outside the data folder: ${newer.length}; with the words of the letter: ${spread.join(', ') || 'none'}`);
  must(!spread.length, `letter contents outside the data folder: ${spread}`);
  must(!written.size, `files written outside: ${[...written].slice(0, 15)}`);
  must(!broken, broken);
});
