// The Electron fuses of the Mac test build (build/mac/test-config.js): those of a release (package.json "electronFuses"),
// except that the main process may be inspected (--inspect), which the scenario scripts in .github/scripts (mac-app.mjs)
// use. A file of its own: electron-builder refuses any key in its configuration that it does not know.
const { build } = require('../../package.json');

module.exports = { ...build.electronFuses, enableNodeCliInspectArguments: true };
