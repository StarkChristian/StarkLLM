// Installs MarkItDown from the catalog through Settings › Connections (connections.js, mcp.js) in Electron, with the real
// package from pypi.org and the runtimes of the installer, and makes one round: a PDF in the chosen folder becomes text,
// a web address and a sound file named .pdf are refused before the server sees them, and the call log says so.
// Needs a runtime folder like the installer's (node build/fetch-runtimes.js writes build/runtime) and the network.
// From desktop/: RUNTIME_ROOT=build npx electron tools/markitdown-try.js   (.github/workflows/connections-markitdown.yml)
const { app, dialog } = require('electron');
const fs = require('fs');
const os = require('os');
const path = require('path');
const url = require('url');

if (!process.env.GITHUB_ACTIONS) throw new Error('only for a throw-away GitHub machine: it downloads and installs a program');
const tmp = (p) => fs.mkdtempSync(path.join(os.tmpdir(), p));
app.setPath('userData', tmp('starkllm-markitdown-'));
app.on('window-all-closed', () => {});
const ok = (cond, what) => { console.log(`${cond ? 'OK  ' : 'FAIL'} ${what}`); if (!cond) process.exitCode = 1; };

// On a Mac, connections that start a program are off in the app until they are shown there (platform-features.js,
// docs/macos-test-plan.md M6). This run switches them on for itself only, to show exactly that.
const features = require('../platform-features');
if (process.platform === 'darwin') {
  console.log('note: programConnections is off on macOS in the app; on for this run only');
  features.featureOn = () => true;
}

// a one-page PDF with one line of text, written by hand (the offsets of the cross-reference table are counted)
function pdf(text) {
  const objects = [
    '<< /Type /Catalog /Pages 2 0 R >>',
    '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
    '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>',
    null,
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
  ];
  const stream = `BT /F1 24 Tf 72 720 Td (${text}) Tj ET`;
  objects[3] = `<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`;
  let out = '%PDF-1.4\n';
  const offsets = [];
  objects.forEach((o, i) => { offsets.push(out.length); out += `${i + 1} 0 obj\n${o}\nendobj\n`; });
  const xref = out.length;
  out += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n${offsets.map((n) => `${String(n).padStart(10, '0')} 00000 n \n`).join('')}`;
  out += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
  return Buffer.from(out, 'latin1');
}

app.whenReady().then(async () => {
  try {
    require('../netguard').initShared(tmp('markitdown-net-'));
    const mcp = require('../mcp');
    const connections = require('../connections');
    const h = {};
    const ipc = { handle: (n, f) => { h[n] = f; } };
    const ev = { sender: { send: (ch, p) => console.log('  progress', p.step, '/', p.total, p.label) } };
    const yes = async () => true;
    const confirm = { addServer: yes, installBundle: yes, installAdvanced: yes, installEntry: yes, runTool: yes, installWritable: yes, allowReading: yes, acceptTools: yes };
    const auditFile = path.join(app.getPath('userData'), 'connections-audit.jsonl');
    mcp.register(ipc, { confirm, fromApp: () => true, log: (l) => console.log('  log:', l), auditFile });
    connections.register(ipc, { confirm, fromApp: () => true, log: (l) => console.log('  log:', l), resourcesPath: path.resolve(process.env.RUNTIME_ROOT || 'build') });

    const folder = tmp('markitdown-folder-');
    fs.writeFileSync(path.join(folder, 'Mahnung.pdf'), pdf('Mahnung 283 vom Finanzamt'));
    fs.writeFileSync(path.join(folder, 'Ansage.pdf'), Buffer.concat([Buffer.from('ID3'), Buffer.from([4, 0, 0, 0, 0, 0]), Buffer.alloc(64, 0xff)]));
    const real = dialog.showOpenDialog;
    dialog.showOpenDialog = async () => ({ canceled: false, filePaths: [folder] });
    // the dialog without a window (as from the main process): a made-up sender has no window to belong to
    let picked;
    try { picked = await h['connections:pick-folder']({}); } finally { dialog.showOpenDialog = real; }
    ok(picked && picked.path === folder, `folder chosen in the dialog ${JSON.stringify(picked)}`);

    const t = Date.now();
    const r = await h['connections:install'](ev, 'markitdown', { folder }, { lang: 'en' });
    ok(r.ok && !r.startError, `installed and started in ${Math.round((Date.now() - t) / 1000)} s ${r.error || ''} ${r.message || ''} ${r.errors ? JSON.stringify(r.errors) : ''} ${r.startError || ''}`);
    const s = r.ok && r.servers.find((x) => x.catalogId === 'markitdown');
    if (!s) throw new Error('not installed');
    ok(s.running && s.tools.some((x) => x.name === 'convert_to_markdown' && x.tier === 'read') && s.enabledTools.length === 0,
      `tools: ${s.tools.map((x) => `${x.name}:${x.tier}`).join(' ')}; all off`);
    ok((await h['mcp:set-tool'](ev, s.id, 'convert_to_markdown', true)).ok, 'convert_to_markdown turned on');

    const name = `ext__${s.id}__convert_to_markdown`;
    const call = (uri) => h['mcp:call'](ev, name, { uri }, { confirmed: true, chatId: 'c1' });
    for (const asked of [path.join(folder, 'Mahnung.pdf'), url.pathToFileURL(path.join(folder, 'Mahnung.pdf')).href, 'Mahnung.pdf']) {
      const c = await call(asked);
      ok(c.ok && !c.invalid && /Mahnung 283 vom Finanzamt/.test(c.result || ''), `the PDF becomes text (${asked}) -> ${JSON.stringify(c).slice(0, 160)}`);
    }
    for (const [asked, why] of [['https://example.com/Mahnung.pdf', 'not-a-file'], [path.join(folder, 'Ansage.pdf'), 'type']]) {
      const c = await call(asked);
      ok(c.ok && c.invalid && /^Error: convert_to_markdown: "uri" .*Nothing was done\.$/.test(c.result || ''), `refused before the server: ${asked} -> ${JSON.stringify(c).slice(0, 200)}`);
      const log = (await h['mcp:audit'](ev, 20)).entries;
      ok(log.some((a) => a.outcome === 'invalid' && a.error === `argument rule: uri ${why}`), `in the call log: argument rule: uri ${why}`);
    }
    const log = (await h['mcp:audit'](ev, 20)).entries;
    ok(log.filter((a) => a.outcome === 'ok').length === 3 && log.filter((a) => a.outcome === 'invalid').length === 2, `call log: ${log.map((a) => a.outcome).join(' ')}`);

    const stopped = await h['mcp:stop-all'](ev);
    ok(stopped.servers.every((x) => !x.running), 'stopped');
    ok((await h['connections:uninstall'](ev, s.id)).ok && mcp.readServers().length === 0, 'removed');
  } catch (e) {
    ok(false, String((e && e.stack) || e).slice(0, 1500));
  }
  app.exit(process.exitCode || 0);
});
