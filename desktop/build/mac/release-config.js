// electron-builder configuration of a Mac release (npm run dist:mac): the configuration of package.json, with the
// Developer ID signature, the signed dmg and Apple's notarization switched on by the secrets in the environment
// (docs/mac-release-secrets.md). A Mac release is never built without them: an unsigned or not notarized app would make
// Gatekeeper refuse it on the users' Macs, and users are never told to get around Gatekeeper.
//
//   CSC_LINK, CSC_KEY_PASSWORD     the Developer ID Application certificate (.p12, base64) and its password
//   APPLE_API_KEY                  the path of the App Store Connect API key (.p8) for notarytool
//   APPLE_API_KEY_ID, APPLE_API_ISSUER   its Key ID and Issuer ID
//   APPLE_TEAM_ID                  the Team ID (the check of the signed app, build/check-signed-mac.js --team)
const fs = require('fs');
const { build } = require('../../package.json');
const notarizeDmgs = require('./notarize-dmg');

const SIGN = ['CSC_LINK', 'CSC_KEY_PASSWORD'];
const NOTARIZE = ['APPLE_API_KEY', 'APPLE_API_KEY_ID', 'APPLE_API_ISSUER', 'APPLE_TEAM_ID'];

// which secrets are there; the names of the missing ones (never their values)
function secrets(env = process.env, exists = fs.existsSync) {
  const has = (name) => typeof env[name] === 'string' && env[name].trim() !== '';
  const missing = [...SIGN, ...NOTARIZE].filter((name) => !has(name));
  if (has('APPLE_API_KEY') && !exists(env.APPLE_API_KEY)) missing.push('APPLE_API_KEY (no file at that path)');
  if (has('APPLE_TEAM_ID') && !/^[A-Z0-9]{10}$/.test(env.APPLE_TEAM_ID)) missing.push('APPLE_TEAM_ID (10 letters and digits)');
  const sign = SIGN.every(has);
  const notarize = sign && missing.every((m) => !m.startsWith('APPLE_'));
  return { sign, notarize, missing };
}

// the release configuration; throws with the names of the missing secrets
function releaseConfig(env = process.env, exists = fs.existsSync) {
  const s = secrets(env, exists);
  if (!s.sign || !s.notarize) {
    throw new Error(`a Mac release needs these secrets (docs/mac-release-secrets.md): ${s.missing.join(', ')}`);
  }
  return {
    ...build,
    mac: { ...build.mac, notarize: true },
    dmg: { ...build.dmg, sign: true },
    afterAllArtifactBuild: ({ artifactPaths }) => { notarizeDmgs(artifactPaths, env); return []; },
  };
}

// electron-builder calls a configuration that is a function, so a test can load this file without the secrets
module.exports = () => releaseConfig();
module.exports.secrets = secrets;
module.exports.releaseConfig = releaseConfig;
