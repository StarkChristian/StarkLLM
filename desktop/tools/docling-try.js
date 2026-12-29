// Installs Docling from the catalog through Settings › Connections in Electron (connection-round.js), with the real
// package from pypi.org and its setup, which downloads the models, and makes one round without the internet:
//  * the setup: which hosts it looks up (a Python audit hook for this run only), how long it takes, how much space;
//  * then the program runs behind a proxy that answers nothing: a PDF becomes text; a scanned PDF (made here) becomes a
//    document without its text, since text recognition is off, and the assistant gets the note of result-rules.js;
//  * a web address, a sound file named .pdf and a picture are refused before the server sees them; the folder tool
//    stays off;
//  * nothing is written to the caches in the user's home folder.
// From desktop/: RUNTIME_ROOT=build npx electron tools/docling-try.js   (.github/workflows/connections-markitdown.yml)
const { BrowserWindow } = require('electron');
const { execFileSync, spawnSync } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');
const zlib = require('zlib');
const { run, tmp } = require('./connection-round');

// a picture with a line of text, drawn by Electron: the text can come only from reading the picture
async function picture(text) {
  const win = new BrowserWindow({ show: false, width: 900, height: 240, webPreferences: { offscreen: true } });
  await win.loadURL(`data:text/html,${encodeURIComponent(`<body style="margin:0;background:#fff"><p style="font:64px Arial,sans-serif;color:#000;margin:60px">${text}</p></body>`)}`);
  await new Promise((r) => setTimeout(r, 500));
  const image = await win.webContents.capturePage();
  win.destroy();
  return image;
}

// a PDF whose only page is that picture, as a scanner makes it: no text in it, only pixels (RGB, deflated)
function scannedPdf(image) {
  const { width, height } = image.getSize();
  const bgra = image.toBitmap();
  const rgb = Buffer.alloc(width * height * 3);
  for (let i = 0, j = 0; i < bgra.length; i += 4, j += 3) { rgb[j] = bgra[i + 2]; rgb[j + 1] = bgra[i + 1]; rgb[j + 2] = bgra[i]; }
  const pixels = zlib.deflateSync(rgb);
  const content = Buffer.from(`q ${width} 0 0 ${height} 0 0 cm /Im1 Do Q`, 'latin1');
  const parts = [];
  const offsets = [];
  let size = 0;
  const add = (b) => { parts.push(b); size += b.length; };
  add(Buffer.from('%PDF-1.4\n', 'latin1'));
  const obj = (n, head, stream) => {
    offsets[n] = size;
    add(Buffer.from(`${n} 0 obj\n${head}\n`, 'latin1'));
    if (stream) { add(Buffer.from('stream\n', 'latin1')); add(stream); add(Buffer.from('\nendstream', 'latin1')); }
    add(Buffer.from('\nendobj\n', 'latin1'));
  };
  obj(1, '<< /Type /Catalog /Pages 2 0 R >>');
  obj(2, '<< /Type /Pages /Kids [3 0 R] /Count 1 >>');
  obj(3, `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${width} ${height}] /Contents 4 0 R /Resources << /XObject << /Im1 5 0 R >> >> >>`);
  obj(4, `<< /Length ${content.length} >>`, content);
  obj(5, `<< /Type /XObject /Subtype /Image /Width ${width} /Height ${height} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /FlateDecode /Length ${pixels.length} >>`, pixels);
  const xref = size;
  add(Buffer.from(`xref\n0 6\n0000000000 65535 f \n${offsets.slice(1).map((n) => `${String(n).padStart(10, '0')} 00000 n \n`).join('')}trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`, 'latin1'));
  return Buffer.concat(parts);
}

// bytes received by this machine so far (Windows: the network adapters; macOS: netstat), and free space where the
// connection goes: the download and the space of the installation, measured from the outside
function received() {
  try {
    if (process.platform === 'win32') return Number(execFileSync('powershell.exe', ['-NoProfile', '-Command', '(Get-NetAdapterStatistics | Measure-Object -Property ReceivedBytes -Sum).Sum'], { encoding: 'utf8' }).trim());
    const lines = execFileSync('netstat', ['-ib'], { encoding: 'utf8' }).split('\n');
    const head = lines[0].trim().split(/\s+/);
    const col = head.indexOf('Ibytes');
    const seen = new Set();
    let sum = 0;
    for (const l of lines.slice(1)) {
      const c = l.trim().split(/\s+/);
      if (!c[0] || c[0].startsWith('lo') || seen.has(c[0]) || !/<Link#/.test(l)) continue;
      seen.add(c[0]);
      sum += Number(c[c.length - (head.length - col)]) || 0;
    }
    return sum;
  } catch { return NaN; }
}
const free = (dir) => { const s = fs.statfsSync(dir); return s.bavail * s.bsize; };
const MB = (n) => Math.round(n / 1048576);

// the reason when a file cannot be read: the same conversion as docling-mcp's local converter, with its traceback
function why(paths, runtimes, file, env) {
  const py = runtimes.envPython({ id: 'docling', package: { runtime: 'uv', name: 'docling-mcp[local]' } }, paths);
  const code = [
    'import sys, traceback',
    'from docling.datamodel.base_models import InputFormat',
    'from docling.datamodel.pipeline_options import PdfPipelineOptions',
    'from docling.document_converter import DocumentConverter, PdfFormatOption',
    'from docling.models.factories import get_ocr_factory',
    'o = PdfPipelineOptions(); o.do_ocr = True; o.ocr_options = get_ocr_factory().create_options(kind="auto"); o.do_table_structure = True',
    'f = PdfFormatOption(pipeline_options=o)',
    'try:',
    '    r = DocumentConverter(format_options={InputFormat.PDF: f, InputFormat.IMAGE: f}).convert(sys.argv[1])',
    '    print("converted:", r.status, r.document.export_to_markdown()[:200])',
    'except Exception:',
    '    traceback.print_exc()',
  ].join('\n');
  const r = spawnSync(py, ['-c', code, file], { env: { ...process.env, ...env }, encoding: 'utf8', timeout: 300000 });
  return `${r.stdout || ''}${r.stderr || ''}`.trim().split(/\r?\n/).slice(-25).join(' | ');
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
  const image = await picture('Rechnung 4711');
  fs.writeFileSync(path.join(folder, 'Rechnung.png'), image.toPNG());
  fs.writeFileSync(path.join(folder, 'Scan.pdf'), scannedPdf(image));
  fs.writeFileSync(path.join(folder, 'Ansage.pdf'), mp3());
  const before = homeCaches().map((d) => sizeMb(d));

  // the setup with the host log (the program itself starts without it)
  const hosts = hostLog();
  const serverEnv = mcp.serverEnv;
  mcp.serverEnv = (extra) => serverEnv({ ...extra, PYTHONPATH: hosts.dir, ROUND_HOSTS_LOG: hosts.file });
  let s;
  const got = received();
  fs.mkdirSync(paths.base, { recursive: true });
  const room = free(paths.base);
  const t = Date.now();
  try { s = await install('docling'); } finally { mcp.serverEnv = serverEnv; }
  console.log(`measured from the outside: received ${MB(received() - got)} MB in ${Math.round((Date.now() - t) / 1000)} s, free space ${MB(room - free(paths.base))} MB less`);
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

  const server = mcp.readServers().find((x) => x.id === s.id);
  // text recognition is off (its models would come from another server when first used): a scan becomes a document
  // without its text, nothing is downloaded for it, and the assistant gets a note instead of an empty document
  for (const [file, text] of [['Mahnung.pdf', /Mahnung 283 vom Finanzamt/], ['Scan.pdf', /^No text was found in this document\. /]]) {
    const t = Date.now();
    const c = await call(s.id, 'convert_document_into_docling_document', { source: file });
    const key = ((c.result || '').match(/"document_key"\s*:\s*"([^"]+)"/) || [])[1];
    ok(c.ok && !c.invalid && key, `${file} read in ${Math.round((Date.now() - t) / 1000)} s -> ${JSON.stringify(c).slice(0, 220)}`);
    if (!key) { console.log(`  why: ${why(paths, runtimes, path.join(folder, file), { ...server.env })}`); continue; }
    const m = await call(s.id, 'export_docling_document_to_markdown', { document_key: key });
    ok(m.ok && text.test(m.result || ''), `${file} as text -> ${JSON.stringify(m.result || m).slice(0, 220)}`);
  }
  for (const [asked, why] of [['https://example.com/Mahnung.pdf', 'not-a-file'], [path.join(folder, 'Ansage.pdf'), 'type'], ['Rechnung.png', 'type']]) {
    const c = await call(s.id, 'convert_document_into_docling_document', { source: asked });
    ok(c.ok && c.invalid && /^Error: convert_document_into_docling_document: "source" .*Nothing was done\.$/.test(c.result || ''), `refused before the server: ${asked}`);
    ok((await audit()).some((a) => a.outcome === 'invalid' && a.error === `argument rule: source ${why}`), `in the call log: argument rule: source ${why}`);
  }
  for (const k of ['HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'http_proxy', 'https_proxy', 'all_proxy', 'NO_PROXY', 'no_proxy']) delete process.env[k];
  const after = homeCaches().map((d) => sizeMb(d));
  ok(after.every((n, i) => n === before[i]), `nothing new in the caches of the home folder (${homeCaches().map((d, i) => `${path.basename(d)} ${before[i]}->${after[i]} MB`).join(', ')})`);
});
