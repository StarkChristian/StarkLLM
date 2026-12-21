// electron-builder configuration of the Mac test build (npm run dist:mac-test): the release configuration of package.json
// without electron-builder's signing (it needs a certificate, and skips pull requests); adhoc-sign.js signs instead.
//
// The Electron fuses: those of a release (package.json "electronFuses"), except that the main process may be inspected
// (--inspect), which the scenario scripts in .github/scripts (mac-app.mjs) use. They are set here, before the ad-hoc
// signature: electron-builder would set them after "afterPack", and a changed program file loses its signature.
const { build } = require('../../package.json');
const adhocSign = require('./adhoc-sign');

const fuses = { ...build.electronFuses, enableNodeCliInspectArguments: true };
const release = { ...build };
delete release.electronFuses;

module.exports = {
  ...release,
  mac: { ...build.mac, target: [{ target: 'dir', arch: ['arm64'] }], identity: null, sign: null, hardenedRuntime: false },
  afterPack: async (context) => {
    await require('../check-package')(context);
    await context.packager.addElectronFuses(context, await context.packager.generateFuseConfig(fuses));
    await (adhocSign.default || adhocSign)(context);
  },
};
module.exports.fuses = fuses;
