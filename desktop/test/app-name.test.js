// A test or development copy is called "StarkLLM Dev" and so has its own key in the Mac Keychain (app-name.js); a
// release keeps its name. The folder of the files does not move.
const test = require('node:test');
const assert = require('node:assert/strict');
const { applyAppName, isTestBuild, DEV_NAME } = require('../app-name');

function fakeApp({ isPackaged }) {
  const app = { isPackaged, name: 'StarkLLM', paths: { userData: '/Users/u/Library/Application Support/StarkLLM' } };
  app.getName = () => app.name;
  app.setName = (n) => { app.name = n; app.paths.userData = `/Users/u/Library/Application Support/${n}`; };
  app.getPath = (k) => app.paths[k];
  app.setPath = (k, v) => { app.paths[k] = v; };
  return app;
}

test('a release keeps its name', () => {
  const app = fakeApp({ isPackaged: true });
  assert.equal(applyAppName(app, { productName: 'StarkLLM' }), 'StarkLLM');
  assert.equal(app.name, 'StarkLLM');
});

test('a test build (build/mac/test-config.js) is StarkLLM Dev, its folder unchanged', () => {
  const app = fakeApp({ isPackaged: true });
  assert.equal(applyAppName(app, { starkllmTestBuild: true }), DEV_NAME);
  assert.equal(app.name, 'StarkLLM Dev');
  assert.equal(app.paths.userData, '/Users/u/Library/Application Support/StarkLLM');
});

test('a development start (not packaged) is StarkLLM Dev', () => {
  assert.equal(isTestBuild({ isPackaged: false }, {}), true);
  const app = fakeApp({ isPackaged: false });
  applyAppName(app, {});
  assert.equal(app.name, DEV_NAME);
});

test('the package.json of the release has no test mark, the test configuration sets it', () => {
  assert.equal(require('../package.json').starkllmTestBuild, undefined);
  const config = require('../build/mac/test-config.js');
  assert.equal(config.extraMetadata.starkllmTestBuild, true);
});
