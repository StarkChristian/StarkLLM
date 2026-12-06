// The ad-hoc signature of the Mac test build: inside-out, hardened runtime, the plan's entitlements.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { signingPlan, signApp } = require('../build/mac/adhoc-sign');
const config = require('../build/mac/test-config');
const pkg = require('../package.json');

function fakeApp() {
  const app = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-app-')), 'StarkLLM.app');
  const put = (rel, program = true) => {
    const f = path.join(app, ...rel.split('/'));
    fs.mkdirSync(path.dirname(f), { recursive: true });
    fs.writeFileSync(f, program ? Buffer.from('cffaedfe00', 'hex') : 'text');
  };
  put('Contents/MacOS/StarkLLM');
  put('Contents/Info.plist', false);
  put('Contents/Frameworks/Electron Framework.framework/Versions/A/Electron Framework');
  put('Contents/Frameworks/Electron Framework.framework/Versions/A/Libraries/libffmpeg.dylib');
  put('Contents/Frameworks/StarkLLM Helper.app/Contents/MacOS/StarkLLM Helper');
  put('Contents/Resources/engine-native/runtime/bin/python3.11');
  put('Contents/Resources/engine-native/runtime/lib/python3.11/site-packages/x/_x.so');
  put('Contents/Resources/engine-native/engine.json', false);
  put('Contents/Resources/runtime/node/bin/node');
  return app;
}

test('signing goes inside-out: program files, helpers and frameworks, then the app', () => {
  const app = fakeApp();
  const plan = signingPlan(app);
  const order = plan.map((s) => path.relative(app, s.path).split(path.sep).join('/'));
  assert.equal(order.at(-1), '', 'the app is last');
  assert.deepEqual(order.slice(-3, -1).sort(), ['Contents/Frameworks/Electron Framework.framework', 'Contents/Frameworks/StarkLLM Helper.app']);
  for (const f of ['runtime/bin/python3.11', 'site-packages/x/_x.so', 'node/bin/node', 'Libraries/libffmpeg.dylib']) assert.equal(order.filter((o) => o.endsWith(f)).length, 1, f);
  assert.ok(!order.some((o) => /MacOS\/|\.json$|\.plist$|Versions\/A\/Electron Framework$/.test(o)), 'main programs are signed with their bundle');
  const kind = (end) => plan[order.findIndex((o) => o.endsWith(end))].entitlements;
  assert.deepEqual([kind('Helper.app'), kind('node'), kind('python3.11'), kind('Electron Framework.framework'), plan.at(-1).entitlements], ['app', 'node', 'none', 'none', 'app']);
});

test('an app with macOS metadata files is not signed: they get lost when it is copied', () => {
  for (const name of ['._config.json', '.DS_Store']) {
    const app = fakeApp();
    fs.writeFileSync(path.join(app, 'Contents', 'Resources', name), 'x');
    assert.throws(() => signingPlan(app), /metadata file/);
  }
});

test('every signature has the hardened runtime; library validation is off only in this test signature', () => {
  const calls = [];
  const seen = new Set();
  signApp(fakeApp(), { log: () => {}, run: (cmd, args) => { calls.push(args); const i = args.indexOf('--entitlements'); if (i > 0) seen.add(fs.readFileSync(args[i + 1], 'utf8')); } });
  const signed = calls.slice(0, -1);
  assert.ok(signed.length >= 7 && signed.every((a) => a.join(' ').includes('--sign - --timestamp=none --options runtime --entitlements ')));
  assert.deepEqual(calls.at(-1).slice(0, 3), ['--verify', '--deep', '--strict']);
  assert.ok([...seen].every((t) => t.includes('disable-library-validation')));
  for (const n of ['app', 'node', 'none']) {
    const release = fs.readFileSync(path.join(__dirname, '..', 'build', 'mac', `entitlements.${n}.plist`), 'utf8');
    assert.doesNotMatch(release, /disable-library-validation|get-task-allow|allow-dyld|camera/, n);
  }
});

test('the test build is the release configuration without a certificate, and publishes nothing', () => {
  assert.equal(config.mac.identity, null);
  assert.equal(config.appId, pkg.build.appId);
  assert.deepEqual(config.extraResources, pkg.build.extraResources);
  assert.ok(!('identity' in pkg.build.mac) && pkg.build.afterPack === './build/check-package.js', 'the release configuration is not signed ad-hoc');
  assert.match(pkg.scripts['dist:mac-test'], /--config build\/mac\/test-config\.js .*--publish never/);
});
