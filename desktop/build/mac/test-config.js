// electron-builder configuration of the Mac test build (npm run dist:mac-test): the release configuration of package.json
// without electron-builder's signing (it needs a certificate, and skips pull requests); adhoc-sign.js signs instead.
//
// The Electron fuses (test-fuses.js) are set here, before the ad-hoc signature: electron-builder would set them after
// "afterPack", and a changed program file loses its signature.
const { build } = require('../../package.json');
const adhocSign = require('./adhoc-sign');

const fuses = require('./test-fuses');
const release = { ...build };
delete release.electronFuses;

module.exports = {
  ...release,
  // the app is called "StarkLLM Dev": its own key in the Keychain, never the one of the installed StarkLLM (app-name.js)
  extraMetadata: { ...build.extraMetadata, starkllmTestBuild: true },
  mac: { ...build.mac, target: [{ target: 'dir', arch: ['arm64'] }], identity: null, sign: null, hardenedRuntime: false },
  afterPack: async (context) => {
    await require('../check-package')(context);
    await context.packager.addElectronFuses(context, await context.packager.generateFuseConfig(fuses));
    await (adhocSign.default || adhocSign)(context);
  },
};
