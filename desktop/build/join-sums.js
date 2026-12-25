// Puts the line of the Mac disk image into the SHA256SUMS of a release.
// release-sign.js writes SHA256SUMS on the Windows PC with the Windows files only; the dmg is built and notarized in
// .github/workflows/desktop-release-mac.yml, whose artifact holds SHA256SUMS-mac (dmg and zip). install.sh on a Mac
// stops when SHA256SUMS has no line for the dmg, so both have to be one file before the upload.
//
//   node build/join-sums.js <SHA256SUMS> <SHA256SUMS-mac>
//
// Only the .dmg lines are taken (the zip is not uploaded: docs/mac-release-page.md). The file is written again in place.
// Stops without writing when a line is not "<64 hex>  <name>", when there is no dmg line, or when SHA256SUMS already
// names the dmg with another value.
const fs = require('fs');

const LINE = /^([0-9a-f]{64}) [ *](\S.*)$/;

function parse(text, label) {
  const out = [];
  for (const raw of text.split(/\r?\n/)) {
    if (!raw.trim()) continue;
    const m = LINE.exec(raw.trim().replace(/^([0-9A-Fa-f]{64})/, (h) => h.toLowerCase()));
    if (!m) throw new Error(`${label}: not a checksum line: ${raw}`);
    out.push({ sha: m[1], name: m[2] });
  }
  return out;
}

/** The text of the joined SHA256SUMS: every line of `sums`, then the dmg lines of `macSums` it does not have yet. */
function joinSums(sums, macSums) {
  const win = parse(sums, 'SHA256SUMS');
  const dmgs = parse(macSums, 'SHA256SUMS-mac').filter((l) => l.name.endsWith('.dmg'));
  if (!dmgs.length) throw new Error('SHA256SUMS-mac has no line for a .dmg file');
  const out = [...win];
  for (const d of dmgs) {
    const have = win.find((l) => l.name === d.name);
    if (have && have.sha !== d.sha) throw new Error(`SHA256SUMS already names ${d.name} with another value`);
    if (!have) out.push(d);
  }
  return out.map((l) => `${l.sha}  ${l.name}\n`).join('');
}

if (require.main === module) {
  const [sumsFile, macFile] = process.argv.slice(2);
  if (!sumsFile || !macFile) {
    console.error('usage: node build/join-sums.js <SHA256SUMS> <SHA256SUMS-mac>');
    process.exit(2);
  }
  try {
    const text = joinSums(fs.readFileSync(sumsFile, 'utf8'), fs.readFileSync(macFile, 'utf8'));
    fs.writeFileSync(sumsFile, text);
    process.stdout.write(text);
  } catch (e) {
    console.error(`FAILED: ${e.message}`);
    process.exit(1);
  }
}

module.exports = { joinSums };
