'use strict';

// How long what the phone link keeps stays good, and how it is kept (phonelink.js):
//  * The certificate's private key is sealed by the key store of the computer (seal/unseal: DPAPI on Windows, the
//    Keychain on macOS) in phone-link-key.sealed. A plain phone-link-key.pem of an older version is sealed and removed
//    at the next start. Without the key store the key stays a file only this user may read. A sealed key that cannot be
//    opened (another computer or user) gives a new certificate: phones then pair again. A key store that is closed
//    (the Keychain question of a Mac not answered, or answered no) is no such key: then nothing is made or removed.
//  * A phone that has not been used for TOKEN_IDLE_DAYS is no longer let in (its token stays unusable); it pairs again.
//  * A phone's own session at the engine (POST /auth/phone-session, 90 days) is renewed by this PC while the phone is
//    used, once it is older than SESSION_RENEW_DAYS; a phone left unused that long needs its account signed in again.

const fs = require('fs');
const path = require('path');
const { createSelfSigned, fingerprintOf } = require('./selfcert');

const DAY = 24 * 60 * 60 * 1000;
const TOKEN_IDLE_DAYS = 180;
const SESSION_RENEW_DAYS = 30;

// keychain-gate.js KeyStoreError: the store is not open now, which says nothing about the sealed key
const storeClosed = (e) => Boolean(e) && typeof e.code === 'string' && e.code.startsWith('keychain-');

// prefix: the file names (pin-rollover.js keeps the next certificate under another one); make: create one when none
// is there (else null). A certificate made here comes back with created: true. seal/unseal may return a promise (a Mac
// reads its Keychain off the main thread, keychain-gate.js), so this returns a promise.
async function loadCertificate({ dir, seal = null, unseal = null, log = () => {}, create = createSelfSigned, prefix = 'phone-link', make = true }) {
  const plainPath = path.join(dir, `${prefix}-key.pem`);
  const sealedPath = path.join(dir, `${prefix}-key.sealed`);
  const certPath = path.join(dir, `${prefix}-cert.pem`);
  const sealKey = async (keyPem) => {
    if (!seal) return false;
    try {
      fs.writeFileSync(sealedPath, await seal(keyPem), { mode: 0o600 });
      return true;
    } catch (e) {
      log(`phone link: the certificate's key is kept as a file (${e.message})`);
      return false;
    }
  };
  let certPem = null;
  try { certPem = fs.readFileSync(certPath, 'utf8'); } catch { /* none yet */ }
  if (certPem && fs.existsSync(sealedPath) && unseal) {
    try {
      return { keyPem: await unseal(fs.readFileSync(sealedPath, 'utf8')), certPem, fingerprint: fingerprintOf(certPem) };
    } catch (e) {
      // the key store is closed (a Mac whose Keychain question was not answered or answered no): the key is still good
      // and is opened once the store is; a new certificate now would make every phone pair again
      if (storeClosed(e)) throw e;
      log(`phone link: the sealed key could not be opened (${e.message}); a new certificate is made, phones pair again`);
      certPem = null;
    }
  } else if (certPem && fs.existsSync(plainPath)) {
    const keyPem = fs.readFileSync(plainPath, 'utf8');
    if (await sealKey(keyPem)) {
      fs.rmSync(plainPath, { force: true });
      log("phone link: the certificate's key is now sealed by the key store of this computer");
    }
    return { keyPem, certPem, fingerprint: fingerprintOf(certPem) };
  }
  if (!make) return null;
  const made = create(); // without the computer's name: with TLS 1.2 a certificate is sent in the clear
  fs.mkdirSync(dir, { recursive: true });
  if (await sealKey(made.keyPem)) fs.rmSync(plainPath, { force: true });
  else { fs.writeFileSync(plainPath, made.keyPem, { mode: 0o600 }); fs.rmSync(sealedPath, { force: true }); }
  fs.writeFileSync(certPath, made.certPem);
  log('phone link: certificate created');
  return { ...made, created: true };
}

/** a phone not used for TOKEN_IDLE_DAYS (since lastSeen, or since pairing) */
function idleExpired(device, now) {
  const last = Date.parse(device.lastSeen || device.created || '');
  return Number.isFinite(last) && now - last > TOKEN_IDLE_DAYS * DAY;
}

/** the phone's own session should be renewed now (older than SESSION_RENEW_DAYS, or of an age not written down) */
function sessionDue(device, now) {
  if (!device.session && !device.sessionAt) return false;
  const at = Date.parse(device.sessionAt || '');
  return !Number.isFinite(at) || now - at > SESSION_RENEW_DAYS * DAY;
}

module.exports = { loadCertificate, idleExpired, sessionDue, TOKEN_IDLE_DAYS, SESSION_RENEW_DAYS };
