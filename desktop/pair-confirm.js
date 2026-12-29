'use strict';

// A new phone is paired only after the person at this computer allows it (Settings > Phone shows its name and a
// six-digit code; the phone shows the same code, worked out on its own from the pairing link and its own nonce).
// Only one request waits at a time. The phone's request stays open while the window asks; see phonelink.js pair().
// Shared test cases: desktop/test/fixtures/pair-match.json (the phone apps read the same file).

const crypto = require('crypto');

const WAIT_MS = 120 * 1000;
const NONCE = /^[A-Za-z0-9_-]{16,64}$/;

// The code both screens show: HMAC-SHA256 keyed with the pairing code over a label, the certificate fingerprint and
// the phone's nonce; the first 8 bytes as a number, its last six decimal digits.
function matchCode(code, fingerprint, nonce) {
  const mac = crypto.createHmac('sha256', Buffer.from(String(code), 'utf8'))
    .update(`starkllm-match-v1\n${fingerprint}\n${nonce}`).digest();
  return (mac.readBigUInt64BE(0) % 1000000n).toString().padStart(6, '0');
}

const validNonce = (nonce) => typeof nonce === 'string' && NONCE.test(nonce);

// ask() resolves with 'allow', 'refuse', 'timeout' or 'gone' (the phone closed its request); 'busy' at once when
// another request is waiting. answer() is the click in the window. current() is what the window shows.
function createPairConfirm({ onChange = () => {}, waitMs = WAIT_MS, now = () => Date.now() } = {}) {
  let waiting = null;            // { id, name, match, expiresAt, done }

  function finish(outcome) {
    if (!waiting) return;
    const w = waiting;
    waiting = null;
    clearTimeout(w.timer);
    w.done(outcome);
    onChange();
  }

  return {
    ask({ name, match, res }) {
      if (waiting) return Promise.resolve('busy');
      return new Promise((done) => {
        const id = crypto.randomBytes(8).toString('hex');
        waiting = { id, name: String(name || ''), match: match || '', expiresAt: now() + waitMs, done };
        waiting.timer = setTimeout(() => { if (waiting && waiting.id === id) finish('timeout'); }, waitMs);
        // the response closes before it was written: the phone cancelled or left (its socket is gone)
        if (res && typeof res.once === 'function') {
          res.once('close', () => { if (!res.writableEnded && waiting && waiting.id === id) finish('gone'); });
        }
        onChange();
      });
    },
    answer(id, allow) {
      if (!waiting || waiting.id !== id) return false;
      finish(allow ? 'allow' : 'refuse');
      return true;
    },
    cancel() { finish('refuse'); },
    current() {
      return waiting ? { id: waiting.id, name: waiting.name, match: waiting.match, expiresAt: waiting.expiresAt } : null;
    }
  };
}

module.exports = { createPairConfirm, matchCode, validNonce, WAIT_MS };
