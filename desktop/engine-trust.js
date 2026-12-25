// How the desktop app knows that what answers at the engine's port is its own engine (backend/app/core/app_auth.py is the
// other side). Before StarkLLM opens its window on it, or sends it a key, a password or a session, the engine proves that
// it knows this installation's SECRET_KEY:
//
//  * the app sends a random challenge, the engine answers with a nonce and HMAC(secret, challenge, nonce, port). The port
//    is the one the engine listens on: the proof counts for that address;
//  * a request that only the app may make carries an HMAC over method, path, body, challenge and nonce. The engine takes
//    it once, for a minute; the secret itself is never sent;
//  * the data key and the mail passwords are encrypted for that one request.
//
// An engine without this answer (also one of 2.7.0 or older) is not used. No Electron here.
const crypto = require('crypto');
const http = require('http');
const { onThisPc } = require('./local-address');

const PROOF_PATH = '/api/v1/engine/proof';
const PROOF_CONTEXT = 'starkllm-engine-proof-v1';
const REQUEST_CONTEXT = 'starkllm-app-request-v1';
const SEAL_CONTEXT = 'starkllm-app-seal-v1';
const TRUST_MS = 2000; // an engine that is not the app's own child process proves itself again after this time
const ASK_MS = 20000; // how long a busy PC may take for one answer
const PAGE_MS = 30000; // ... when a page of the window is loaded
const OWN_ENGINE_MS = 60000; // the app's own running engine is asked again for this long when it does not answer

class EngineTrustError extends Error {
  // code: 'engine-unreachable' (nothing answers), 'engine-busy' (it says that it is busy) or 'engine-not-ours' (something
  // answers without a valid proof). reason, when it is certain: 'other-key' or 'example-key' (an engine of StarkLLM)
  constructor(code, message, reason = '') {
    super(message);
    this.code = code;
    this.reason = reason;
  }
}

const mac = (secret, context, ...parts) => crypto.createHmac('sha256', secret).update([context, ...parts].join('\n')).digest();

function equalHex(a, b) {
  if (!/^[0-9a-f]{64}$/.test(String(a)) || !/^[0-9a-f]{64}$/.test(String(b))) return false;
  return crypto.timingSafeEqual(Buffer.from(a, 'hex'), Buffer.from(b, 'hex'));
}

// A small fetch for the engine: only http://127.0.0.1, no redirects, no proxy. -> { ok, status, headers, text(), json() }
function localFetch(url, { method = 'GET', headers = {}, body, signal, timeoutMs = 30000 } = {}) {
  return new Promise((resolve, reject) => {
    const u = new URL(url);
    if (u.protocol !== 'http:' || u.hostname !== '127.0.0.1') {
      reject(new Error(`not an address of this computer: ${u.hostname}`));
      return;
    }
    const data = body == null ? null : Buffer.from(body);
    const req = http.request({ hostname: u.hostname, port: u.port || 80, path: u.pathname + u.search, method, signal, timeout: timeoutMs,
      agent: false, // a connection of its own: a kept one may be closed by a busy engine before it answers
      headers: { ...headers, ...(data ? { 'Content-Length': data.length } : {}) } }, (res) => {
      const chunks = [];
      let size = 0;
      res.on('data', (c) => {
        size += c.length;
        if (size > 4 * 1024 * 1024) { req.destroy(new Error('the answer is too long')); return; }
        chunks.push(c);
      });
      res.on('error', reject);
      res.on('end', () => {
        const text = Buffer.concat(chunks).toString('utf8');
        resolve({ ok: res.statusCode >= 200 && res.statusCode < 300, status: res.statusCode, headers: { get: (n) => res.headers[String(n).toLowerCase()] || null },
          text: async () => text, json: async () => JSON.parse(text) });
      });
    });
    req.on('timeout', () => req.destroy(new Error('no answer in time')));
    req.on('error', reject);
    req.end(data || undefined);
  });
}

function portOf(base) {
  const u = new URL(base);
  return Number(u.port) || (u.protocol === 'https:' ? 443 : 80);
}

const originOf = (base) => new URL(base).origin;

// -> { challenge, nonce }: the engine at `base` (http://127.0.0.1:<port>) is ours. Throws EngineTrustError.
async function prove({ base, secret, fetchImpl = localFetch, timeoutMs = ASK_MS }) {
  if (!secret) throw new EngineTrustError('engine-not-ours', 'this installation has no key');
  const challenge = crypto.randomBytes(32).toString('hex');
  let res;
  try {
    res = await fetchImpl(`${originOf(base)}${PROOF_PATH}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ challenge }),
      redirect: 'error', signal: AbortSignal.timeout(timeoutMs) });
  } catch (e) {
    const error = new EngineTrustError('engine-unreachable', `the engine does not answer (${(e && e.message) || e})`);
    // it took the connection (or nothing said that it is not there) but did not answer in time
    error.slow = e && (e.name === 'TimeoutError' || e.name === 'AbortError' || e.message === 'no answer in time');
    throw error;
  }
  if (res.status === 503) throw new EngineTrustError('engine-busy', 'the engine is busy (503)');
  let answer = null;
  let said = null;
  try {
    said = await res.json();
    answer = res.ok ? said : null;
  } catch (e) {
    // no JSON: not our engine
  }
  if (res.status === 403 && said && /published example key/.test(String(said.detail))) throw new EngineTrustError('engine-not-ours', 'the engine runs with a published example key', 'example-key');
  const nonce = answer && typeof answer.nonce === 'string' ? answer.nonce : '';
  if (!/^[0-9a-f]{96}$/.test(nonce)
    || !equalHex(answer.proof, mac(secret, PROOF_CONTEXT, challenge, nonce, String(portOf(base))).toString('hex'))) {
    throw new EngineTrustError('engine-not-ours', 'the program that answers at this address is not the engine of this StarkLLM',
      /^[0-9a-f]{96}$/.test(nonce) && answer.v === 1 && /^[0-9a-f]{64}$/.test(String(answer.proof)) && answer.port === portOf(base) ? 'other-key' : '');
  }
  return { challenge, nonce };
}

function seal(secret, { challenge, nonce }, path, plain) {
  const iv = crypto.randomBytes(12);
  const c = crypto.createCipheriv('aes-256-gcm', mac(secret, SEAL_CONTEXT, challenge, nonce), iv);
  c.setAAD(Buffer.from(path));
  const data = Buffer.concat([c.update(Buffer.from(plain)), c.final(), c.getAuthTag()]);
  return { iv: iv.toString('hex'), data: data.toString('hex') };
}

// One request that only the desktop app may make. body: an object (JSON); sealed: an object the engine alone can read,
// sent as the body. Proves the engine first. Returns the response; throws EngineTrustError.
async function appRequest({ apiUrl, secret, path, method = 'POST', body, sealed, headers = {}, fetchImpl = localFetch, timeoutMs = ASK_MS }) {
  const proof = await prove({ base: apiUrl, secret, fetchImpl, timeoutMs });
  const text = sealed !== undefined ? JSON.stringify(seal(secret, proof, path, JSON.stringify(sealed))) : body !== undefined ? JSON.stringify(body) : '';
  const tag = mac(secret, REQUEST_CONTEXT, method.toUpperCase(), path, proof.challenge, proof.nonce,
    crypto.createHash('sha256').update(text).digest('hex')).toString('hex');
  return fetchImpl(`${originOf(apiUrl)}${path}`, {
    method,
    headers: { ...headers, ...(text ? { 'Content-Type': 'application/json' } : {}), 'X-StarkLLM-App': `${proof.challenge}.${proof.nonce}.${tag}` },
    ...(text ? { body: text } : {}),
    redirect: 'error',
    signal: AbortSignal.timeout(timeoutMs)
  });
}

// Remembers which addresses proved themselves. check(base): asks now. current(base): asks only when it has to: never again
// while the engine is the app's own running child process (nobody else can have its port), else every TRUST_MS.
// An engine that does not answer in time, or says that it is busy, while the app's own child process runs is busy, not
// gone: it is asked again. Only that: an answer without a valid proof counts at once. An answer counts for the process that
// ran when it was asked, and only when nothing was forgotten meanwhile; else it is asked again.
function createEngineTrust({ secret, ownEngine = () => false, fetchImpl = localFetch, now = () => Date.now(), trustMs = TRUST_MS, ownMs = OWN_ENGINE_MS, pauseMs = 500 }) {
  const known = new Map(); // origin -> { at, own }
  const asking = new Map();
  let generation = 0; // counts what was forgotten
  const own = () => ownEngine() || null;

  async function ask(key, timeoutMs) {
    const until = Date.now() + ownMs;
    for (let changes = 0; ; ) {
      const before = own();
      const then = generation;
      const proven = known.has(key);
      try {
        await prove({ base: key, secret: secret(), fetchImpl, timeoutMs });
        if (own() === before && generation === then) {
          known.set(key, { at: now(), own: before });
          return { ok: true };
        }
        changes += 1;
        if (changes >= 5) return { ok: false, code: 'engine-unreachable', message: 'the engine changed while it was asked', reason: '' };
      } catch (e) {
        const busy = e.code === 'engine-busy' || e.code === 'engine-unreachable';
        // an engine in Docker that proved itself before and is slow now: asked again as well, the request waits
        if (busy && (own() || (proven && (e.slow || e.code === 'engine-busy'))) && generation === then && Date.now() < until) {
          await new Promise((r) => setTimeout(r, pauseMs));
          continue;
        }
        known.delete(key);
        return { ok: false, code: e.code === 'engine-busy' ? (before ? 'engine-unreachable' : 'engine-not-ours') : e.code || 'engine-not-ours', message: e.message, reason: e.reason || '' };
      }
    }
  }

  function check(base, { timeoutMs = ASK_MS } = {}) {
    const origin = originOf(base);
    const key = `${origin} ${timeoutMs} ${generation}`; // a question with more time does not share the end of one with less
    if (asking.has(key)) return asking.get(key);
    const p = ask(origin, timeoutMs).finally(() => asking.delete(key));
    asking.set(key, p);
    return p;
  }

  async function current(base) {
    const k = known.get(originOf(base));
    if (k && (k.own ? k.own === own() : own() === null && now() - k.at < trustMs)) return true;
    return (await check(base)).ok;
  }

  return { check, current, forget: () => { generation += 1; known.clear(); }, ours: async (base) => (await check(base)).ok,
    // '' or, when it is certain that another engine of StarkLLM answers: 'other-key', 'example-key'
    reason: async (base) => (await check(base)).reason || '' };
}

// Every request of the window to its engine (netguard.js, attachSession): only to an engine that proved itself. A page is
// loaded only after it proved itself now, with more time; the requests of the page use what is known of it.
// null: not a request to the engine.
function createEngineGate({ appUrl, apiUrl, trust }) {
  return (details) => {
    const url = onThisPc(details.url);
    const origin = originText(url);
    if (!origin || (origin !== originText(onThisPc(appUrl)) && origin !== originText(apiUrl()))) return null;
    return details.resourceType === 'mainFrame' ? trust.check(origin, { timeoutMs: PAGE_MS }).then((r) => r.ok) : trust.current(origin);
  };
}

function originText(url) {
  try {
    const o = new URL(url).origin;
    return o === 'null' ? null : o;
  } catch (e) {
    return null;
  }
}

module.exports = { EngineTrustError, localFetch, prove, seal, appRequest, createEngineTrust, createEngineGate, PAGE_MS, PROOF_PATH, PROOF_CONTEXT, REQUEST_CONTEXT, SEAL_CONTEXT, TRUST_MS };
