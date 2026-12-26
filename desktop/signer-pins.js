// The signing keys a Windows update of StarkLLM may carry, in addition to the publisher name check of electron-updater.
//
// A key pin is the SHA-256 (hex) of the certificate's public key as Windows gives it (X509Certificate.GetPublicKey(),
// for RSA the PKCS#1 RSAPublicKey). The same list is in scripts/install/install.ps1 ($KnownKeyPins); a test keeps the
// two equal. How to add the key of a renewed certificate before it is used: docs/signing-on-owner-pc.md, "Key pins".
'use strict';
const crypto = require('crypto');
const { execFile: nodeExecFile } = require('child_process');
const { system32 } = require('./programs');

const KEY_PINS = Object.freeze([
  // Certum Code Signing 2021 CA, RSA 3072, certificate valid 16 Nov 2026 to 16 Nov 2027
  // (thumbprint 2E476A92C1DC0C18F8F0D1E557376D16FD5A2F30)
  '4f17c2a1a0b8833551bad3416eb0ed90de581a76e47bc58b300525534f341caa'
]);

const PIN_RE = /^[0-9a-f]{64}$/;

// The file comes in through the environment, so no path is ever part of the command text. PowerShell only hands over
// the certificate (RawData); Node computes the pin. This also works in Constrained Language Mode (App Control /
// AppLocker PCs), where .NET classes such as SHA256 cannot be used from PowerShell.
const PIN_SCRIPT = "$ErrorActionPreference = 'Stop'; " +
  '(Get-AuthenticodeSignature -LiteralPath $env:STARKLLM_PIN_FILE).SignerCertificate | Select-Object RawData | ConvertTo-Json -Compress';

// The key pin of a DER certificate: SHA-256 of its public key as PKCS#1 (what Windows' GetPublicKey() gives for RSA).
function keyPinOfCertificate(der) {
  const key = new crypto.X509Certificate(der).publicKey;
  return crypto.createHash('sha256').update(key.export({ type: 'pkcs1', format: 'der' })).digest('hex');
}

// The key pin of a signed file (Windows), or null when it has no signer certificate.
function keyPinOf(file, { execFile = nodeExecFile, timeoutMs = 20000 } = {}) {
  const env = { ...process.env, STARKLLM_PIN_FILE: file };
  delete env.PSModulePath; // Windows PowerShell cannot load its own modules with a PowerShell 7 module path
  return new Promise((resolve, reject) => {
    execFile(system32('powershell', env), ['-NoProfile', '-NonInteractive', '-Command', PIN_SCRIPT],
      { env, windowsHide: true, timeout: timeoutMs, encoding: 'utf8', maxBuffer: 1024 * 1024 }, (error, stdout) => {
        if (error) return reject(error);
        const text = String(stdout || '').trim();
        if (!text) return resolve(null);
        try {
          const raw = JSON.parse(text).RawData;
          if (!Array.isArray(raw) || !raw.length) return resolve(null);
          resolve(keyPinOfCertificate(Buffer.from(raw)));
        } catch (e) {
          reject(new Error(`the signer certificate could not be read: ${e.message}`));
        }
      });
  });
}

// Wraps electron-updater's verifyUpdateCodeSignature (publisherNames, file) => Promise<string|null>: null means the
// update may be installed, a string is the reason it is refused. The publisher name check stays first; the key must
// then be one of the known pins.
function pinnedVerifier(original, { readPin = keyPinOf, pins = KEY_PINS, log = () => {} } = {}) {
  if (typeof original !== 'function') throw new Error('no signature check to extend');
  return async (publisherNames, file) => {
    const first = await original(publisherNames, file);
    if (first) return first;
    let pin;
    try {
      pin = await readPin(file);
    } catch (e) {
      log(`update signature: the signing key could not be read (${e.message})`);
      return `the signing key of the update could not be read: ${e.message}`;
    }
    if (!pin || !pins.includes(pin)) {
      log(`update signature: signing key ${pin || '(none)'} is not one of the known keys; the update is not installed`);
      return `the update is signed with a key this version does not know (${pin || 'none'})`;
    }
    return null;
  };
}

module.exports = { KEY_PINS, PIN_RE, PIN_SCRIPT, keyPinOf, keyPinOfCertificate, pinnedVerifier };
