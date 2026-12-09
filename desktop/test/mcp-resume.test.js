// The privacy switch (#380) stops the tool servers when it closes; back on Connected, those that ran start again.
// node --test test/
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const Module = require('module');

const userData = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-mcp-resume-'));
const load = Module._load;
Module._load = function (name, ...rest) {
  if (name === 'electron') return { app: { getPath: () => userData, getVersion: () => '0.0.0', isPackaged: false, on() {} }, ipcMain: { handle() {} } };
  return load.call(this, name, ...rest);
};
const mcp = require('../mcp');
Module._load = load;

// tool servers that are programs are off on macOS (platform-features.js)
const NOT_ON_MAC = process.platform === 'darwin';
const FAKE = path.join(__dirname, '..', 'testdata', 'fake-mcp-server.js');
const server = (id) => ({ id, name: id, transport: 'stdio', kind: 'manual', command: process.execPath, args: [FAKE], env: {}, enabledTools: [] });
const waitFor = async (fn, ms = 5000) => {
  const t0 = Date.now();
  while (!fn()) {
    if (Date.now() - t0 > ms) throw new Error('waited too long');
    await new Promise((r) => setTimeout(r, 20));
  }
};

test('closing stops the tool servers, Connected starts those that ran and only those', { skip: NOT_ON_MAC }, async () => {
  let offline = false;
  fs.writeFileSync(path.join(userData, 'mcp-servers.json'), JSON.stringify([server('one'), server('two'), server('three')]));
  const h = {};
  const realTimeout = global.setTimeout;
  global.setTimeout = (fn, ms, ...a) => (ms === 5000 ? 0 : realTimeout(fn, ms, ...a)); // not the start five seconds after the app's
  try {
    mcp.register({ handle: (n, fn) => { h[n] = fn; } }, { fromApp: () => true, offline: () => offline, auditFile: path.join(userData, 'audit.jsonl') });
  } finally {
    global.setTimeout = realTimeout;
  }
  const running = () => mcp.view().filter((s) => s.running).map((s) => s.id).sort();
  try {
    await mcp.start(server('one'));
    await mcp.start(server('two'));
    assert.deepStrictEqual(running(), ['one', 'two']);

    offline = true; // Offline
    mcp.stopEverything();
    assert.deepStrictEqual(running(), []);
    mcp.stopEverything(); // Offline -> Confidential: what ran is not forgotten
    assert.deepStrictEqual(mcp.startAgain(), [], 'nothing starts while the switch is closed');

    offline = false; // Connected
    assert.deepStrictEqual(mcp.startAgain().sort(), ['one', 'two'], '"three" never ran');
    await waitFor(() => running().length === 2);
    assert.deepStrictEqual(mcp.startAgain(), [], 'once only');

    // the user stopped them all while the switch was closed: nothing comes back
    offline = true;
    mcp.stopEverything();
    await h['mcp:stop-all']({});
    offline = false;
    assert.deepStrictEqual(mcp.startAgain(), []);

    // closed while a server starts: it does not stay, and it comes back with Connected
    const starting = mcp.start(server('three'));
    offline = true;
    mcp.stopEverything();
    await assert.rejects(starting, /fully offline/);
    assert.deepStrictEqual(running(), []);
    offline = false;
    assert.deepStrictEqual(mcp.startAgain(), ['three']);
    await waitFor(() => running().length === 1);
  } finally {
    mcp.stopAll();
  }
});

test('main.js starts them again only when the switch is back on Connected', () => {
  const main = fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf8');
  const fn = main.slice(main.indexOf('async function switchAppAndEngineLevel('));
  assert.match(fn, /if \(on\) mcp\.stopEverything\(\);/);
  assert.match(fn, /const r = await switchLevel\(\{ guard, level, setEngine \}\);\s*if \(r\.level === 'connected'\) mcp\.startAgain\(\);/);
  const src = fs.readFileSync(path.join(__dirname, '..', 'mcp.js'), 'utf8');
  assert.match(src, /stopEverything: stopForLevel, startAgain/);
  assert.match(src, /'mcp:stop', allowed\(async \(_e, id\) => \{ resume\.delete\(String\(id\)\);/, 'a server the user stopped stays stopped');
});
