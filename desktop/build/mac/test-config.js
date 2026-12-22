// electron-builder configuration of the Mac test build (npm run dist:mac-test): the release configuration of package.json
// without electron-builder's signing (it needs a certificate, and skips pull requests); adhoc-sign.js signs instead.
const { build } = require('../../package.json');
const adhocSign = require('./adhoc-sign');

module.exports = {
  ...build,
  // the app is called "StarkLLM Dev": its own key in the Keychain, never the one of the installed StarkLLM (app-name.js)
  extraMetadata: { ...(build.extraMetadata || {}), starkllmTestBuild: true },
  mac: { ...build.mac, target: [{ target: 'dir', arch: ['arm64'] }], identity: null, sign: null, hardenedRuntime: false },
  afterPack: async (context) => {
    await require('../check-package')(context);
    await (adhocSign.default || adhocSign)(context);
  },
};
