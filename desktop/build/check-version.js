// The version of a build may be a final one ("2.8.1") or a test build "-beta.N" ("2.8.1-beta.1"), nothing else.
// Owner, 8 Dec 2026: a "2.8.0-rc4" test build could not update itself to 2.8.0. electron-updater's GitHub provider
// accepts for a pre-release version only releases of the same label or "alpha"/"beta" (updates.js now asks it for final
// releases only, so older test builds update too); "-beta.N" keeps test builds on the label electron-updater knows.
// Run before every build (npm run dist, npm run dist:test):
//   node build/check-version.js
const path = require('path');

const ALLOWED = /^\d+\.\d+\.\d+(-beta\.\d+)?$/;

/** null when the version is allowed, else the reason. */
function versionProblem(version) {
  const v = String(version || '');
  if (ALLOWED.test(v)) return null;
  const m = v.match(/^(\d+\.\d+\.\d+)-([0-9A-Za-z.-]+)$/);
  if (m) return `"${v}": a test build is named ${m[1]}-beta.N (for example ${m[1]}-beta.1), not "-${m[2]}"`;
  return `"${v}" is not a version like 2.8.1 or 2.8.1-beta.1`;
}

module.exports = { versionProblem };

if (require.main === module) {
  const { version } = require(path.join(__dirname, '..', 'package.json'));
  const problem = versionProblem(version);
  if (problem) {
    console.error(`The version is not built: ${problem}. See RELEASE_CHECKLIST.md, "Test builds".`);
    process.exit(1);
  }
  console.log(`Version ${version}.`);
}
