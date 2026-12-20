// After everything is packed (release-config.js: afterAllArtifactBuild): the signed dmg is notarized too and gets its own
// ticket. electron-builder notarizes only the app inside, and Gatekeeper refuses a downloaded dmg without a ticket
// ("Unnotarized Developer ID"). Stapling changes the dmg after its checksum went into latest-mac.yml; a Mac update takes
// the zip, so the dmg's line there is not used.
const { execFileSync } = require('child_process');

const run = (file, args) => execFileSync(file, args, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'inherit'], maxBuffer: 16 * 1024 * 1024 });

function notarizeDmgs(artifactPaths, env = process.env, exec = run) {
  const dmgs = artifactPaths.filter((p) => p.endsWith('.dmg'));
  for (const dmg of dmgs) {
    const key = ['--key', env.APPLE_API_KEY, '--key-id', env.APPLE_API_KEY_ID, '--issuer', env.APPLE_API_ISSUER];
    const result = JSON.parse(exec('xcrun', ['notarytool', 'submit', dmg, ...key, '--wait', '--output-format', 'json']));
    if (result.status !== 'Accepted') throw new Error(`Apple did not accept the dmg: ${result.status} (submission ${result.id})`);
    exec('xcrun', ['stapler', 'staple', dmg]);
    console.log('notarized and stapled: the dmg');
  }
  return dmgs;
}

module.exports = notarizeDmgs;
