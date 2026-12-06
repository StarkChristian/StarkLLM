// The document bank (step one): its lock "confirm with this PC", and that neither a phone, a web task nor a tool
// server has a way to it.
const test = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const { createDocbankLock, makeTicket, ticketKey, powershell, AVAILABLE_SCRIPT, VERIFY_SCRIPT } = require('../docbank-lock');
const { isAllowed, neededLevel, ALLOWED } = require('../phonelink');

// a checkout on Windows may have CRLF line ends: the source is read with LF
const read = (name) => fs.readFileSync(path.join(__dirname, '..', name), 'utf8').replace(/\r\n/g, '\n');

function parse(ticket) {
  const [stamp, nonce, method, sig] = ticket.split('.');
  return { stamp: Number(stamp), nonce, method, sig, body: `${stamp}.${nonce}.${method}` };
}

test('the ticket is the one the engine checks', () => {
  // the same two values are asserted in backend/tests/test_document_bank.py
  assert.equal(ticketKey('s'), 'c81cd955519e983972ab43ee255a6f4bfa272ea3946bfc957680a852caed0916');
  assert.equal(makeTicket('s', 'device', 1700000000000, 'abc'),
    '1700000000.abc.device.ab8a2fb79f5fa587ae5281a3adddc79193508c88e81e600ba7d89d1b4ed2e52e');
  const a = parse(makeTicket('secret', 'device'));
  const b = parse(makeTicket('secret', 'device'));
  assert.notEqual(a.nonce, b.nonce);                                   // every ticket is new
  assert.ok(Math.abs(a.stamp - Date.now() / 1000) < 5);
  assert.equal(a.sig, crypto.createHmac('sha256', ticketKey('secret')).update(a.body).digest('hex'));
  assert.throws(() => makeTicket('secret', 'anything'));
});

test('Windows confirms: a ticket only after "Verified"', async () => {
  const asked = [];
  let answer = 'Verified';
  const runPs = async (script, env) => {
    asked.push({ script, env });
    return script === AVAILABLE_SCRIPT ? 'Available' : answer;
  };
  const lock = createDocbankLock({ platform: 'win32', runPs, secret: () => 'secret' });
  assert.deepEqual(await lock.info(), { available: true, platform: 'win32' });
  const yes = await lock.confirm('StarkLLM: open the document bank');
  assert.equal(yes.ok, true);
  assert.equal(parse(yes.ticket).method, 'device');
  assert.equal(asked.filter((a) => a.script === AVAILABLE_SCRIPT).length, 1);     // asked once, then remembered
  const verify = asked.find((a) => a.script === VERIFY_SCRIPT);
  assert.equal(verify.env.STARKLLM_CONFIRM_TEXT, 'StarkLLM: open the document bank');
  for (const refused of ['Canceled', 'RetriesExhausted', 'DeviceBusy', '', 'anything else']) {
    answer = refused;
    const no = await lock.confirm('x');
    assert.equal(no.ok, false);
    assert.equal(no.ticket, undefined);
    assert.equal(no.reason, refused === 'Canceled' ? 'cancelled' : 'refused');
  }
  // PowerShell itself fails: no ticket
  const broken = createDocbankLock({ platform: 'win32', secret: () => 'secret',
    runPs: async (script) => { if (script === AVAILABLE_SCRIPT) return 'Available'; throw new Error('boom'); } });
  assert.deepEqual(await broken.confirm('x'), { ok: false, reason: 'failed' });
});

test('the text Windows shows cannot change the script', async () => {
  let seen = null;
  const lock = createDocbankLock({ platform: 'win32', secret: () => 's',
    runPs: async (script, env) => { if (script === VERIFY_SCRIPT) seen = { script, env }; return script === AVAILABLE_SCRIPT ? 'Available' : 'Verified'; } });
  await lock.confirm("x'); Remove-Item C:\\ -Recurse #\n\"second line\"");
  assert.equal(seen.script, VERIFY_SCRIPT);                               // fixed text, whatever the sentence is
  assert.ok(!seen.env.STARKLLM_CONFIRM_TEXT.includes('\n'));
  for (const script of [AVAILABLE_SCRIPT, VERIFY_SCRIPT]) {
    assert.ok(!script.includes('"'));
    assert.ok(!/EncodedCommand|Invoke-Expression|iex\b|DownloadString|Net\.WebClient/i.test(script));
  }
  assert.match(VERIFY_SCRIPT, /RequestVerificationAsync\(\$env:STARKLLM_CONFIRM_TEXT\)/);
  await assert.rejects(powershell('Write-Output "x"', {}, () => { throw new Error('must not run'); }));
  // how PowerShell is started: no profile, no window, nothing but the fixed script
  let call = null;
  await powershell(AVAILABLE_SCRIPT, { A: 'b' }, (file, args, opts, cb) => { call = { file, args, opts }; cb(null, 'Available\r\n'); });
  assert.match(call.file, /[\\/]System32[\\/]WindowsPowerShell[\\/]v1\.0[\\/]powershell\.exe$/i);
  assert.deepEqual(call.args, ['-NoProfile', '-NonInteractive', '-Command', AVAILABLE_SCRIPT]);
  assert.equal(call.opts.windowsHide, true);
  assert.equal(call.opts.env.A, 'b');
});

test('a PC without such a confirmation: the ticket says so, and Windows is not asked', async () => {
  for (const state of ['DeviceNotPresent', 'NotConfiguredForUser', 'DisabledByPolicy']) {
    const scripts = [];
    const lock = createDocbankLock({ platform: 'win32', secret: () => 'secret', runPs: async (script) => { scripts.push(script); return state; } });
    assert.equal((await lock.info()).available, false);
    const r = await lock.confirm('x');
    assert.equal(r.ok, true);
    assert.equal(r.method, 'none');
    assert.equal(parse(r.ticket).method, 'none');
    assert.ok(!scripts.includes(VERIFY_SCRIPT));
  }
  const linux = createDocbankLock({ platform: 'linux', secret: () => 'secret', runPs: async () => { throw new Error('no PowerShell here'); } });
  assert.equal((await linux.confirm('x')).method, 'none');
});

test('no answer from the availability check: no ticket, and it is asked again', async () => {
  let calls = 0;
  const scripts = [];
  const lock = createDocbankLock({ platform: 'win32', secret: () => 'secret', runPs: async (script) => {
    scripts.push(script);
    if (script === AVAILABLE_SCRIPT && ++calls === 1) throw new Error('timed out');
    return script === AVAILABLE_SCRIPT ? 'Available' : 'Verified';
  } });
  assert.deepEqual(await lock.confirm('x'), { ok: false, reason: 'failed' });
  assert.ok(!scripts.includes(VERIFY_SCRIPT));
  const next = await lock.confirm('x');                                  // asked again, and Windows confirms
  assert.equal(next.ok, true);
  assert.equal(parse(next.ticket).method, 'device');
  const mac = createDocbankLock({ platform: 'darwin', secret: () => 'secret',
    touchId: { canPromptTouchID: () => { throw new Error('no answer'); } } });
  assert.deepEqual(await mac.confirm('x'), { ok: false, reason: 'failed' });
});

test('a Mac asks with Touch ID', async () => {
  const prompts = [];
  let reject = false;
  const touchId = { canPromptTouchID: () => true, promptTouchID: async (text) => { prompts.push(text); if (reject) throw new Error('cancelled'); } };
  const lock = createDocbankLock({ platform: 'darwin', touchId, secret: () => 'secret' });
  assert.equal((await lock.confirm('open')).method, 'device');
  assert.deepEqual(prompts, ['open']);
  reject = true;
  assert.deepEqual(await lock.confirm('open'), { ok: false, reason: 'cancelled' });
  const none = createDocbankLock({ platform: 'darwin', touchId: { canPromptTouchID: () => false }, secret: () => 'secret' });
  assert.equal((await none.confirm('open')).method, 'none');
});

test('only the app page may ask, and the page gets a ticket and nothing else', () => {
  const main = read('main.js');
  const start = main.indexOf('function registerDocbankHandlers');
  const handlers = main.slice(start, main.indexOf('\n}\n', start));
  assert.equal((handlers.match(/ipcMain\.handle\(/g) || []).length, 2);
  assert.equal((handlers.match(/fromAppPage\(event\)/g) || []).length, 2);
  assert.match(main, /\n  registerDocbankHandlers\(\);/);
  const preload = read('preload.js');
  const from = preload.indexOf('docbank: {');
  const bridge = preload.slice(from, preload.indexOf('\n  },', from));
  assert.deepEqual(bridge.match(/'docbank:[\w-]+'/g), ["'docbank:lock-info'", "'docbank:confirm'"]);
  assert.doesNotMatch(bridge, /secret|ticketKey|makeTicket/i);
});

test('a phone has no way to the document bank', () => {
  const paths = ['/api/v1/docbank/status', '/api/v1/docbank/kinds', '/api/v1/docbank/open', '/api/v1/docbank/lock',
    '/api/v1/docbank/documents', '/api/v1/docbank/documents/1', '/api/v1/docbank/documents/1/files/1',
    '/api/v1/docbank/documents/1/files/1/export', '/api/v1/docbank/suggest', '/api/v1/docbank/recognise',
    '/api/v1/docbank/settings', '/api/v1/docbank/documents/from-workspace', '/api/v1/docbank', '/api/v1/docbank/'];
  for (const p of paths) {
    for (const method of ['GET', 'POST', 'PUT', 'DELETE', 'PATCH']) {
      assert.ok(!isAllowed(method, p), `${method} ${p}`);
      assert.equal(neededLevel(method, p), null);
      assert.ok(!isAllowed(method, p + '?x=1'));
    }
  }
  // the list names every engine call a phone may make, each anchored at both ends: none can be stretched to the bank
  for (const [, re] of ALLOWED) {
    assert.ok(re.source.startsWith('^') && re.source.endsWith('$'), re.source);
    assert.ok(!/docbank/i.test(re.source));
    assert.ok(!re.test('/api/v1/docbank/documents') && !re.test('/api/v1/documents/1/../../docbank/documents'));
  }
});

test('web tasks, tool servers, the browser window and the phone link do not know the bank', () => {
  const mustNotKnow = ['webtask-core.js', 'webtask.js', 'webtask-page.js', 'webtask-bar.js', 'webtask-bar-preload.js', 'tool-policy.js',
    'mcp.js', 'mcp-client.js', 'mcpb.js', 'phonelink.js', 'phone-direct.js', 'phone-relay.js', 'terminal-core.js', 'browser-core.js',
    'connections.js', 'connections-core.js', 'schedule-core.js'];
  for (const name of mustNotKnow) assert.ok(!/docbank/i.test(read(name)), `${name} must not know the document bank`);
  const knowing = fs.readdirSync(path.join(__dirname, '..')).filter((f) => f.endsWith('.js') && /docbank/i.test(read(f))).sort();
  assert.deepEqual(knowing, ['docbank-lock.js', 'main.js', 'preload.js']);
  // a web task opens web addresses; the engine on this PC is none it may be sent to with the user's session
  const { webUrl } = require('../webtask-core');
  assert.equal(webUrl('file:///C:/Users/x/AppData/Roaming/StarkLLM/data/starkllm.db'), null);
});
