// The engine's side of engine-trust.js for tests, written from the description of the protocol (backend/app/core/app_auth.py).
// fakeEngine({ secret }) -> { fetchImpl, seen, urls }; serveEngine({ secret, port }) -> a real server on 127.0.0.1.
const crypto = require('crypto');
const http = require('http');

const mac = (secret, ...parts) => crypto.createHmac('sha256', secret).update(parts.join('\n')).digest();

function createEngine({ secret, answer = () => ({ status: 200, body: {} }) }) {
  const nonces = new Set();
  const seen = [];
  function handle({ method, path, headers, body, port }) {
    if (path === '/api/v1/engine/proof') {
      const { challenge } = JSON.parse(body);
      const nonce = crypto.randomBytes(48).toString('hex');
      nonces.add(nonce);
      return { status: 200, body: { v: 1, nonce, port, proof: mac(secret, 'starkllm-engine-proof-v1', challenge, nonce, String(port)).toString('hex') } };
    }
    const [challenge, nonce, tag] = String(headers['X-StarkLLM-App'] || headers['x-starkllm-app'] || '').split('.');
    const want = mac(secret, 'starkllm-app-request-v1', method, path, challenge, nonce, crypto.createHash('sha256').update(body || '').digest('hex')).toString('hex');
    if (tag !== want || !nonces.delete(nonce)) {
      seen.push({ method, path, refused: true, body });
      return { status: 403, body: { detail: 'Only the StarkLLM desktop app may do this.' } };
    }
    let value = body ? JSON.parse(body) : null;
    if (value && value.iv && value.data) {
      const data = Buffer.from(value.data, 'hex');
      const d = crypto.createDecipheriv('aes-256-gcm', mac(secret, 'starkllm-app-seal-v1', challenge, nonce), Buffer.from(value.iv, 'hex'));
      d.setAAD(Buffer.from(path));
      d.setAuthTag(data.subarray(data.length - 16));
      value = JSON.parse(Buffer.concat([d.update(data.subarray(0, data.length - 16)), d.final()]).toString('utf8'));
    }
    seen.push({ method, path, value, body, headers });
    return answer({ method, path, value });
  }
  return { handle, seen };
}

// a fetch that answers like an engine on the port of the address
function fakeEngine(opts) {
  const e = createEngine(opts);
  const urls = [];
  const fetchImpl = async (url, o = {}) => {
    const u = new URL(url);
    urls.push(url);
    const r = e.handle({ method: o.method || 'GET', path: u.pathname, headers: o.headers || {}, body: o.body || '', port: Number(u.port) || 80 });
    return { ok: r.status < 300, status: r.status, json: async () => r.body };
  };
  return { fetchImpl, seen: e.seen, urls };
}

function serveEngine({ port = 0, host = '127.0.0.1', delayMs = 0, ...opts }) {
  const e = createEngine(opts);
  const server = http.createServer((q, r) => {
    let body = '';
    q.on('data', (c) => { body += c; });
    q.on('end', async () => {
      if (delayMs) await new Promise((res) => setTimeout(res, delayMs));
      const out = e.handle({ method: q.method, path: q.url, headers: q.headers, body, port: server.address().port });
      r.writeHead(out.status, { 'content-type': 'application/json' });
      r.end(JSON.stringify(out.body));
    });
  });
  return new Promise((resolve) => {
    server.listen(port, host, () => resolve({ server, seen: e.seen, base: `http://127.0.0.1:${server.address().port}`, close: () => { server.closeAllConnections(); server.close(); } }));
  });
}

module.exports = { createEngine, fakeEngine, serveEngine, mac };
