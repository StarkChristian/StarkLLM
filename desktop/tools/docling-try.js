// Installs Docling from the catalog through Settings › Connections in Electron (connection-round.js), with the real
// package from pypi.org and its setup, which downloads the models, and makes one round without the internet:
//  * the setup: which hosts it looks up (a Python audit hook for this run only), how long it takes, how much space;
//  * then the program runs behind a proxy that answers nothing: a PDF and a picture with text (made here) become text;
//  * a web address and a sound file named .pdf are refused before the server sees them; the folder tool stays off;
//  * nothing is written to the caches in the user's home folder.
// From desktop/: RUNTIME_ROOT=build npx electron tools/docling-try.js   (.github/workflows/connections-markitdown.yml)
const { BrowserWindow } = require('electron');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { run, tmp } = require('./connection-round');

// a picture with a line of text, drawn by Electron: the text can come only from reading the picture
async function picture(text) {
  const win = new BrowserWindow({ show: false, width: 900, height: 240, webPreferences: { offscreen: true } });
  await win.loadURL(`data:text/html,${encodeURIComponent(`<body style="margin:0;background:#fff"><p style="font:64px Arial,sans-serif;color:#000;margin:60px">${text}</p></body>`)}`);
  await new Promise((r) => setTimeout(r, 500));
  const png = (await win.webContents.capturePage()).toPNG();
  win.destroy();
  return png;
}

// the hosts a Python program looks up, written to a file (only for the setup of this run: mcp.serverEnv is wrapped)
function hostLog() {
  const dir = tmp('round-hosts-');
  const file = path.join(dir, 'hosts.txt');
  fs.writeFileSync(path.join(dir, 'sitecustomize.py'), [
    'import os, sys',
    "_log = os.environ.get('ROUND_HOSTS_LOG')",
    'def _hook(event, args):',
    "    if _log and event in ('socket.getaddrinfo', 'socket.connect'):",
    "        with open(_log, 'a', encoding='utf-8') as f:",
    "            f.write(event + ' ' + repr(args[0] if event == 'socket.getaddrinfo' else args[1]) + chr(10))",
    'sys.addaudithook(_hook)',
    '',
  ].join('\n'));
  return { dir, file, read: () => { try { return [...new Set(fs.readFileSync(file, 'utf8').split(/\r?\n/).filter(Boolean))]; } catch { return []; } } };
}

const homeCaches = () => ['huggingface', 'docling', 'modelscope'].map((d) => path.join(os.homedir(), '.cache', d));

run(async ({ h, ev, folder, ok, install, call, audit, mcp, runtimes, paths, pdf, mp3, sizeMb }) => {
  fs.writeFileSync(path.join(folder, 'Mahnung.pdf'), pdf('Mahnung 283 vom Finanzamt'));
  fs.writeFileSync(path.join(folder, 'Rechnung.png'), await picture('Rechnung 4711'));
  fs.writeFileSync(path.join(folder, 'Ansage.pdf'), mp3());
  const before = homeCaches().map((d) => sizeMb(d));

  // the setup with the host log (the program itself starts without it)
  const hosts = hostLog();
  const serverEnv = mcp.serverEnv;
  mcp.serverEnv = (extra) => serverEnv({ ...extra, PYTHONPATH: hosts.dir, ROUND_HOSTS_LOG: hosts.file });
  let s;
  try { s = await install('docling'); } finally { mcp.serverEnv = serverEnv; }
  console.log(`setup looked up: ${hosts.read().join(' | ') || 'nothing'}`);
  const own = runtimes.ownTools(paths, 'docling');
  console.log(`space: program ${sizeMb(own.uvTools)} MB, models and caches ${sizeMb(path.join(paths.base, 'data', 'docling'))} MB, uv download cache ${sizeMb(paths.uvCache)} MB, python ${sizeMb(paths.uvPython)} MB`);
  console.log(`data folder: ${fs.readdirSync(path.join(paths.base, 'data', 'docling')).join(' ')}`);

  // from here on nothing answers on the network: a proxy that does not exist
  await h['mcp:stop-all'](ev);
  for (const k of ['HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'http_proxy', 'https_proxy', 'all_proxy']) process.env[k] = 'http://127.0.0.1:9';
  process.env.NO_PROXY = ''; process.env.no_proxy = '';
  const started = await h['mcp:start'](ev, s.id);
  s = started.servers.find((x) => x.id === s.id);
  ok(s.running, `started again without the network: ${s.tools.map((x) => `${x.name}:${x.tier}`).join(' ')}`);
  ok(s.enabledTools.length === 0, 'all tools off');
  ok((await h['mcp:set-tool'](ev, s.id, 'convert_directory_files_into_docling_document', true)).error, 'the folder tool cannot be turned on');
  for (const t of ['convert_document_into_docling_document', 'export_docling_document_to_markdown']) ok((await h['mcp:set-tool'](ev, s.id, t, true)).ok, `${t} turned on`);

  for (const [file, text] of [['Mahnung.pdf', /Mahnung 283 vom Finanzamt/], ['Rechnung.png', /Rechnung\s*4711/i]]) {
    const t = Date.now();
    const c = await call(s.id, 'convert_document_into_docling_document', { source: file });
    const key = ((c.result || '').match(/"document_key"\s*:\s*"([^"]+)"/) || [])[1];
    ok(c.ok && !c.invalid && key, `${file} read in ${Math.round((Date.now() - t) / 1000)} s -> ${JSON.stringify(c).slice(0, 220)}`);
    if (!key) continue;
    const m = await call(s.id, 'export_docling_document_to_markdown', { document_key: key });
    ok(m.ok && text.test(m.result || ''), `${file} as text -> ${JSON.stringify(m.result || m).slice(0, 220)}`);
  }
  for (const [asked, why] of [['https://example.com/Mahnung.pdf', 'not-a-file'], [path.join(folder, 'Ansage.pdf'), 'type']]) {
    const c = await call(s.id, 'convert_document_into_docling_document', { source: asked });
    ok(c.ok && c.invalid && /^Error: convert_document_into_docling_document: "source" .*Nothing was done\.$/.test(c.result || ''), `refused before the server: ${asked}`);
    ok((await audit()).some((a) => a.outcome === 'invalid' && a.error === `argument rule: source ${why}`), `in the call log: argument rule: source ${why}`);
  }
  for (const k of ['HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'http_proxy', 'https_proxy', 'all_proxy', 'NO_PROXY', 'no_proxy']) delete process.env[k];
  const after = homeCaches().map((d) => sizeMb(d));
  ok(after.every((n, i) => n === before[i]), `nothing new in the caches of the home folder (${homeCaches().map((d, i) => `${path.basename(d)} ${before[i]}->${after[i]} MB`).join(', ')})`);
});
