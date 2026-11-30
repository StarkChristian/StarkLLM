// electron-builder configuration of the Mac test build (npm run dist:mac-test): the release configuration of package.json
// without electron-builder's own signing (it needs a certificate, and skips pull requests); adhoc-sign.js signs instead.
const { build } = require('../../package.json');

module.exports = {
  ...build,
  mac: { ...build.mac, target: [{ target: 'dir', arch: ['arm64'] }], identity: null, hardenedRuntime: false },
  afterPack: require('path').join(__dirname, 'adhoc-sign.js'),
};
