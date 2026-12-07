'use strict';
// static dist + /api proxy to the theme-study engine (127.0.0.1:8440). serve.js <dist> <port>
const http = require('http'); const fs = require('fs'); const path = require('path');
const [dist, port] = [process.argv[2], Number(process.argv[3] || 8441)];
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.png': 'image/png', '.ico': 'image/x-icon', '.json': 'application/json', '.woff2': 'font/woff2', '.txt': 'text/plain' };
http.createServer((req, res) => {
  if (req.url.startsWith('/api/') || req.url.startsWith('/v1/')) {
    const p = http.request({ host: '127.0.0.1', port: 8440, path: req.url, method: req.method, headers: req.headers }, (r) => { res.writeHead(r.statusCode, r.headers); r.pipe(res); });
    p.on('error', () => { res.writeHead(502); res.end(); });
    req.pipe(p); return;
  }
  let f = path.join(dist, decodeURIComponent(req.url.split('?')[0]));
  if (!f.startsWith(dist) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) f = path.join(dist, 'index.html');
  res.writeHead(200, { 'Content-Type': TYPES[path.extname(f)] || 'application/octet-stream' });
  fs.createReadStream(f).pipe(res);
}).listen(port, '127.0.0.1', () => console.log('serving', dist, 'on', port));
