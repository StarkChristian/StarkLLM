// A test or development copy of the desktop app is called "StarkLLM Dev". On a Mac, Electron's safeStorage keeps its key
// in the Keychain under "<name of the app> Safe Storage", and the Keychain gives it only to the signature that made it:
// a test copy (signed ad-hoc, or not packaged) named "StarkLLM" would ask for the key of the installed StarkLLM. With its
// own name it makes and uses its own key and never touches the user's. Its folder of files stays the same
// (--starkllm-profile moves it, test-profile.js). A release (package.json without "starkllmTestBuild") keeps its name.
const DEV_NAME = 'StarkLLM Dev';

function isTestBuild(app, pkg) {
  return !app.isPackaged || Boolean(pkg && pkg.starkllmTestBuild);
}

// main.js, first, before anything uses the name or the key store
function applyAppName(app, pkg = require('./package.json')) {
  if (!isTestBuild(app, pkg) || typeof app.setName !== 'function') return app.name; // (a stand-in for Electron in tests may have no setName)
  const userData = app.getPath('userData');
  app.setName(DEV_NAME);
  app.setPath('userData', userData);
  return DEV_NAME;
}

module.exports = { applyAppName, isTestBuild, DEV_NAME };
