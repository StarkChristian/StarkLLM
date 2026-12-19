// Stands in for GitHub's release pages on a throw-away Windows machine (update-from-public.yml, "before-publishing"), so
// that the in-app update is tested with the signed files of a draft release: nobody else is offered it yet.
//   node scripts/release/release-stand-in.js <folder with the release files> <version> <pfx file> <log file>
const fs = require('fs');
const https = require('https');
const path = require('path');

if (!process.env.GITHUB_ACTIONS) throw new Error('only for a throw-away GitHub machine');
const [dir, version, pfx, logFile] = process.argv.slice(2);
const repo = '/StarkChristian/StarkLLM/releases';
const base = `https://github.com${repo}`;
const at = new Date().toISOString();
const release = {
  tag_name: `v${version}`, name: `StarkLLM ${version}`, draft: false, prerelease: false, created_at: at, published_at: at, html_url: `${base}/tag/v${version}`, body: '',
  assets: fs.readdirSync(dir).map((name) => ({ name, size: fs.statSync(path.join(dir, name)).size, browser_download_url: `${base}/download/v${version}/${name}` })),
};
const atom = `<?xml version="1.0" encoding="UTF-8"?><feed xmlns="http://www.w3.org/2005/Atom"><entry><id>tag:github.com,2008:Repository/1/v${version}</id><updated>${at}</updated><link rel="alternate" type="text/html" href="${base}/tag/v${version}"/><title>StarkLLM ${version}</title><content type="html">-</content></entry></feed>`;

https.createServer({ pfx: fs.readFileSync(pfx), passphrase: 'test' }, (req, res) => {
  const url = new URL(req.url, `https://${req.headers.host}`);
  const send = (status, type, body) => { res.writeHead(status, { 'content-type': type, 'content-length': Buffer.byteLength(body) }); res.end(body); log(status); };
  const log = (status) => fs.appendFileSync(logFile, `${status} ${url.host}${url.pathname}\n`);
  if (url.host === 'api.github.com' && url.pathname === `/repos${repo}/latest`) return send(200, 'application/json', JSON.stringify(release));
  if (url.host === 'github.com' && url.pathname === `${repo}.atom`) return send(200, 'application/atom+xml', atom);
  if (url.host === 'github.com' && url.pathname === `${repo}/latest`) return send(200, 'application/json', JSON.stringify(release));
  const name = url.host === 'github.com' && url.pathname.startsWith(`${repo}/download/v${version}/`) ? path.basename(url.pathname) : '';
  const asset = release.assets.find((a) => a.name === name);
  if (!asset) return send(404, 'text/plain', 'not here'); // also the old version's blockmap: the whole installer is loaded then
  res.writeHead(200, { 'content-type': 'application/octet-stream', 'content-length': asset.size });
  fs.createReadStream(path.join(dir, name)).pipe(res).on('finish', () => log(200));
}).listen(443, '127.0.0.1', () => fs.appendFileSync(logFile, 'ready\n'));
