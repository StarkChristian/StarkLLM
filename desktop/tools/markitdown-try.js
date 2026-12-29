// Installs MarkItDown from the catalog through Settings › Connections in Electron (connection-round.js), with the real
// package from pypi.org, and makes one round: a PDF in the chosen folder becomes text, a web address and a sound file
// named .pdf are refused before the server sees them, and the call log says so.
// From desktop/: RUNTIME_ROOT=build npx electron tools/markitdown-try.js   (.github/workflows/connections-markitdown.yml)
const fs = require('fs');
const path = require('path');
const url = require('url');
const { run } = require('./connection-round');

run(async ({ h, ev, folder, ok, install, call, audit, pdf, mp3 }) => {
  fs.writeFileSync(path.join(folder, 'Mahnung.pdf'), pdf('Mahnung 283 vom Finanzamt'));
  fs.writeFileSync(path.join(folder, 'Ansage.pdf'), mp3());
  const s = await install('markitdown');
  ok(s.running && s.tools.some((x) => x.name === 'convert_to_markdown' && x.tier === 'read') && s.enabledTools.length === 0,
    `tools: ${s.tools.map((x) => `${x.name}:${x.tier}`).join(' ')}; all off`);
  ok((await h['mcp:set-tool'](ev, s.id, 'convert_to_markdown', true)).ok, 'convert_to_markdown turned on');

  for (const asked of [path.join(folder, 'Mahnung.pdf'), url.pathToFileURL(path.join(folder, 'Mahnung.pdf')).href, 'Mahnung.pdf']) {
    const c = await call(s.id, 'convert_to_markdown', { uri: asked });
    ok(c.ok && !c.invalid && /Mahnung 283 vom Finanzamt/.test(c.result || ''), `the PDF becomes text (${asked}) -> ${JSON.stringify(c).slice(0, 160)}`);
  }
  for (const [asked, why] of [['https://example.com/Mahnung.pdf', 'not-a-file'], [path.join(folder, 'Ansage.pdf'), 'type']]) {
    const c = await call(s.id, 'convert_to_markdown', { uri: asked });
    ok(c.ok && c.invalid && /^Error: convert_to_markdown: "uri" .*Nothing was done\.$/.test(c.result || ''), `refused before the server: ${asked} -> ${JSON.stringify(c).slice(0, 200)}`);
    ok((await audit()).some((a) => a.outcome === 'invalid' && a.error === `argument rule: uri ${why}`), `in the call log: argument rule: uri ${why}`);
  }
  const log = await audit();
  ok(log.filter((a) => a.outcome === 'ok').length === 3 && log.filter((a) => a.outcome === 'invalid').length === 2, `call log: ${log.map((a) => a.outcome).join(' ')}`);
});
